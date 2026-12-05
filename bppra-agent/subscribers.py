"""Email subscription — visitor apna email dale, naye jobs digest aapke Gmail se.

Flow:
  - Site ke footer box se POST /subscribe (welcome email best-effort)
  - main.py run_once har run me nayi jobs par digest bhejta hai
  - Gmail SMTP free: roz 500 (config -> max_subscribers_per_run se cap)
  - SMTP set na ho to subscribe sirf save karta hai, digest skip hota hai
"""
from datetime import datetime, timezone

import storage
import verify
from notify import emailer

DEFAULT_DIGEST_LIMIT = 50
DIGEST_JOBS_MAX = 10


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _row(row):
    keys = ("id", "email", "status", "source", "created_at", "unsubscribed_at")
    return dict(zip(keys, row))


def list_subscribers(status=None):
    where, params = ("", ())
    if status:
        where, params = ("WHERE status=?", (status,))
    with storage.connect() as conn:
        rows = conn.execute(
            f"SELECT id, email, status, source, created_at, unsubscribed_at"
            f" FROM subscribers {where} ORDER BY id DESC LIMIT 500",
            params,
        ).fetchall()
    return [_row(r) for r in rows]


def active_emails(limit=DEFAULT_DIGEST_LIMIT):
    with storage.connect() as conn:
        rows = conn.execute(
            "SELECT email FROM subscribers WHERE status='active' ORDER BY id LIMIT ?",
            (max(1, int(limit)),),
        ).fetchall()
    return [r[0] for r in rows]


def subscribe(payload, config):
    """Naya subscriber (dobara subscribe = wapas active).

    Email verify kiye bina subscription nahi hota (6-digit code step).
    Returns dict: {ok, subscriber, message, welcome_sent, email_configured}
    """
    email = str(payload.get("email") or "").strip().lower()
    verify.require(email, payload.get("email_token"), "subscription")
    source = str(payload.get("source") or "site")[:60]
    now = _now()
    with storage.connect() as conn:
        conn.execute(
            """INSERT INTO subscribers (email, status, source, created_at)
               VALUES (?, 'active', ?, ?)
               ON CONFLICT(email) DO UPDATE SET
                 status='active', source=excluded.source, unsubscribed_at=NULL""",
            (email, source, now),
        )
        row = conn.execute(
            "SELECT id, email, status, source, created_at, unsubscribed_at"
            " FROM subscribers WHERE email=?",
            (email,),
        ).fetchone()
    result = {"ok": True, "subscriber": _row(row), "welcome_sent": False,
              "email_configured": False, "message": ""}
    cfg = emailer.smtp_config(config)
    result["email_configured"] = emailer.configured(cfg)
    if not result["email_configured"]:
        result["message"] = ("Email saved (SMTP not set — welcome email"
                             " skipped). See .env.example to enable.")
        return result
    ok, message = emailer.send(
        cfg,
        "✅ HireLoom subscription confirmed",
        "\n".join([
            "Your subscription is confirmed! ✅",
            "",
            "You will now get email alerts for new government jobs and",
            "BPPRA tenders — whenever the agent finds a match.",
            "",
            f"Email: {email}",
            "Frequency: on every new-jobs agent run",
            "",
            "Unsubscribe: reply to this email with 'STOP', or use the",
            "unsubscribe button in the site footer.",
            "",
            "— HireLoom Agent",
        ]),
        to=email,
    )
    result["welcome_sent"] = ok
    result["message"] = message
    return result


def unsubscribe(payload):
    """Subscriber ka email poori DB se hatao (row + verification record).

    Wapas aana ho to dobara 6-digit code verify karna parega.
    Returns True agar mila.
    """
    email = str(payload.get("email") or "").strip().lower()
    if not emailer.valid_email(email):
        raise ValueError("invalid email address format")
    with storage.connect() as conn:
        done = conn.execute(
            "DELETE FROM subscribers WHERE email=?",
            (email,),
        ).rowcount
    verify.forget(email)
    return done == 1


def send_digest(config, jobs):
    """Naye jobs ka ek digest email har active subscriber ko.

    Returns (sent, failed, skipped_reason). SMTP off -> (0, 0, reason).
    """
    if not jobs:
        return 0, 0, "no new jobs"
    email_cfg = emailer.smtp_config(config)
    if not emailer.configured(email_cfg):
        return 0, 0, "SMTP not configured (desktop alerts only)"
    limit = int(((config.get("notifications") or {}).get("email") or {})
                .get("max_subscribers_per_run") or DEFAULT_DIGEST_LIMIT)
    recipients = active_emails(limit)
    if not recipients:
        return 0, 0, "no active subscribers"

    site = str(((config.get("notifications") or {}).get("email") or {})
               .get("site_url") or "").rstrip("/")
    top = jobs[:DIGEST_JOBS_MAX]
    lines = [f"New jobs found: {len(jobs)}", ""]
    for job in top:
        lines.append(f"* {job['title']}")
        meta = [job.get("source") or "", job.get("category") or ""]
        if job.get("last_date"):
            meta.append(f"Last date: {job['last_date']}")
        lines.append("   " + " | ".join(m for m in meta if m))
        if job.get("url"):
            lines.append(f"   {job['url']}")
        lines.append("")
    if len(jobs) > len(top):
        lines.append(f"... and {len(jobs) - len(top)} more jobs.")
        lines.append("")
    if site:
        lines.append(f"Full list: {site}/jobs/")
    lines += ["", "Unsubscribe: reply with 'STOP'.", "— HireLoom Agent"]
    subject = f"HireLoom: {len(jobs)} new job" + (
        "s" if len(jobs) != 1 else "") + f" — {datetime.now():%d %b}"
    body = "\n".join(lines)

    sent = failed = 0
    for recipient in recipients:
        ok, _message = emailer.send(email_cfg, subject, body, to=recipient)
        if ok:
            sent += 1
        else:
            failed += 1
    return sent, failed, None
