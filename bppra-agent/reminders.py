"""User ke important items ke reminders - due par Gmail email ya desktop popup.

Flow:
  - UI se POST /reminders (send_now=true ya future remind_at)
  - api_server ka worker thread har 30s + main.py run_once fire_due chalata hai
  - Pehle email (agar SMTP configured), warna Windows desktop popup
  - Claim (status='sending') se do process double-send nahi karte
"""
from datetime import datetime, timedelta, timezone

import storage
from notify import emailer
from notify.desktop import send_desktop

MAX_ATTEMPTS = 5
KINDS = ("job", "notice")
STALE_CLAIM = timedelta(minutes=10)


def _utc_now():
    return datetime.now(timezone.utc)


def _fmt(when):
    return when.astimezone(timezone.utc).isoformat(timespec="seconds")


def _parse_when(value):
    text = str(value or "").strip()
    if not text:
        raise ValueError("remind_at required (ISO datetime)")
    try:
        when = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        raise ValueError("remind_at invalid ISO datetime nahi hai") from None
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    return when.astimezone(timezone.utc)


def _row_to_dict(row):
    keys = ("id", "kind", "item_id", "title", "url", "note", "remind_at",
            "status", "channel", "attempts", "created_at", "sent_at")
    item = dict(zip(keys, row))
    # Crashed process ka purana claim wapas pending.
    if item["status"] == "sending":
        item["status"] = "pending"
    return item


def get(rid):
    with storage.connect() as conn:
        row = conn.execute(
            "SELECT id, kind, item_id, title, url, note, remind_at, status,"
            " channel, attempts, created_at, sent_at FROM reminders WHERE id=?",
            (rid,),
        ).fetchone()
    return _row_to_dict(row) if row else None


def list_reminders(kind=None):
    """Pending pehle (soonest up), phir baqi recent-first."""
    where, params = ("", ())
    if kind:
        if kind not in KINDS:
            raise ValueError("kind job/notice hona chahiye")
        where, params = ("WHERE kind=?", (kind,))
    with storage.connect() as conn:
        rows = conn.execute(
            f"""SELECT id, kind, item_id, title, url, note, remind_at, status,
                       channel, attempts, created_at, sent_at
                FROM reminders {where}
                ORDER BY CASE status WHEN 'pending' THEN 0 WHEN 'sending' THEN 0
                                     ELSE 1 END,
                         CASE status WHEN 'pending' THEN remind_at END ASC,
                         id DESC
                LIMIT 200""",
            params,
        ).fetchall()
    return [_row_to_dict(row) for row in rows]


def create(payload, config):
    """Naya reminder. send_now ya past time = turant deliver.
    Returns (reminder, delivery|None)."""
    kind = str(payload.get("kind") or "").lower()
    if kind not in KINDS:
        raise ValueError("kind job/notice hona chahiye")
    title = str(payload.get("title") or "").strip()
    if not title:
        raise ValueError("title required")
    now = _utc_now()
    if payload.get("send_now") or not payload.get("remind_at"):
        when = now
    else:
        when = _parse_when(payload.get("remind_at"))
    if when > now + timedelta(days=366):
        raise ValueError("remind_at ek saal se aage nahi")
    reminder_id = None
    with storage.connect() as conn:
        cur = conn.execute(
            """INSERT INTO reminders
               (kind, item_id, title, url, note, remind_at, status, created_at)
               VALUES (?,?,?,?,?,?,'pending',?)""",
            (kind, str(payload.get("item_id") or ""), title[:400],
             str(payload.get("url") or "")[:1000],
             str(payload.get("note") or "")[:300],
             _fmt(when), _fmt(now)),
        )
        reminder_id = cur.lastrowid
    reminder = get(reminder_id)
    delivery = None
    if payload.get("send_now") or when <= now:
        delivery = fire_one(reminder_id, config)
        reminder = get(reminder_id)
    return reminder, delivery


def cancel(reminder_id):
    """Sirf pending reminder cancel. Returns True agar cancel hua."""
    with storage.connect() as conn:
        done = conn.execute(
            "UPDATE reminders SET status='cancelled'"
            " WHERE id=? AND status IN ('pending', 'sending')",
            (reminder_id,),
        ).rowcount
    return done == 1


def _claim(reminder_id):
    """Pending -> sending (exclusive). Doosra caller skip karega."""
    now_iso = _fmt(_utc_now())
    stale = _fmt(_utc_now() - STALE_CLAIM)
    with storage.connect() as conn:
        # 10 min se purana stale claim (process crash) wapas pending.
        conn.execute(
            "UPDATE reminders SET status='pending'"
            " WHERE status='sending' AND claim_at < ?",
            (stale,),
        )
        return conn.execute(
            "UPDATE reminders SET status='sending', attempts=attempts+1,"
            " claim_at=? WHERE id=? AND status='pending'",
            (now_iso, reminder_id),
        ).rowcount == 1


def _deliver(row, config):
    """-> (channel|None, message)."""
    cfg = emailer.smtp_config(config)
    subject = f"⏰ HireLoom reminder: {row['title'][:70]}"
    lines = ["HireLoom ne aapko yaad dilaya:", "",
             f"Title: {row['title']}",
             f"Type: {'Government job' if row['kind'] == 'job' else 'BPPRA tender/notice'}"]
    if row["url"]:
        lines.append(f"Link: {row['url']}")
    if row["note"]:
        lines.append(f"Note: {row['note']}")
    lines += ["", f"Reminder set: {row['remind_at']}", "", "— HireLoom Agent"]
    body = "\n".join(lines)

    if emailer.configured(cfg):
        ok, message = emailer.send(cfg, subject, body)
        if ok:
            return "email", message
        # Email fail -> desktop popup fallback, warna retry.
        if send_desktop("⏰ HireLoom reminder", f"{row['title']}\n{row['url'] or ''}"):
            return "desktop", f"{message} · desktop popup bhej diya"
        return None, message
    # SMTP set nahi -> best-effort desktop popup (ya console fallback).
    send_desktop("⏰ HireLoom reminder", f"{row['title']}\n{row['url'] or ''}")
    return "desktop", "email configured nahi - desktop popup bhej di"


def fire_one(reminder_id, config):
    """Ek pending reminder deliver karo. Returns delivery dict ya None."""
    row = get(reminder_id)
    if not row or row["status"] != "pending":
        return None
    if not _claim(reminder_id):
        return None
    attempts = row["attempts"] + 1
    try:
        channel, message = _deliver(row, config)
    except Exception as error:  # noqa: BLE001 - kabhi bhi loop na toote
        channel, message = None, f"deliver fail: {error}"
    now_iso = _fmt(_utc_now())
    with storage.connect() as conn:
        if channel:
            conn.execute(
                "UPDATE reminders SET status='sent', channel=?, sent_at=?"
                " WHERE id=?",
                (channel, now_iso, reminder_id),
            )
        elif attempts >= MAX_ATTEMPTS:
            conn.execute(
                "UPDATE reminders SET status='failed' WHERE id=?", (reminder_id,)
            )
        else:
            conn.execute(
                "UPDATE reminders SET status='pending' WHERE id=?", (reminder_id,)
            )
    if not channel:
        return {"channel": None, "ok": False, "message": message}
    return {"channel": channel, "ok": True, "message": message}


def fire_due(config):
    """Sab due reminders deliver karo. Returns [(id, delivery), ...]."""
    now_iso = _fmt(_utc_now())
    with storage.connect() as conn:
        ids = [r[0] for r in conn.execute(
            "SELECT id FROM reminders WHERE status='pending' AND remind_at <= ?"
            " ORDER BY remind_at LIMIT 25",
            (now_iso,),
        ).fetchall()]
    fired = []
    for reminder_id in ids:
        try:
            delivery = fire_one(reminder_id, config)
        except Exception as error:  # noqa: BLE001
            print(f"[reminders] id={reminder_id} fail: {error}")
            continue
        if delivery:
            fired.append((reminder_id, delivery))
    return fired
