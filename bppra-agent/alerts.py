"""Keyword alert rules — panel-level reminders (jobs aur notices alag-alag).

Flow:
  - Site ke Alerts tab se POST /alerts (keywords + optional category/section)
  - main.py run_once / api_server notices refresh par nayi cheez milti hai
  - Rule match hua to seedha Gmail SMTP email (SMTP off -> logged as skipped)
  - alert_log me har email ka record; rule ek hi item par dobara mail nahi bhejta
"""
from datetime import datetime, timezone

import storage
import verify
from notify import emailer

KINDS = ("job", "notice")
LOG_LIMIT = 50


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _parse_iso(value):
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None


def _rule_dict(row):
    keys = ("id", "kind", "keywords", "filter", "email", "enabled", "matches",
            "created_at", "last_match_at")
    return dict(zip(keys, row))


def _log_dict(row):
    keys = ("id", "rule_id", "kind", "title", "url", "matched", "status",
            "message", "created_at")
    return dict(zip(keys, row))


RULE_COLS = ("id, kind, keywords, filter, email, enabled, matches,"
             " created_at, last_match_at")
LOG_COLS = "id, rule_id, kind, title, url, matched, status, message, created_at"


def list_rules(kind=None):
    where, params = ("", ())
    if kind:
        if kind not in KINDS:
            raise ValueError("kind must be job or notice")
        where, params = ("WHERE kind=?", (kind,))
    with storage.connect() as conn:
        rows = conn.execute(
            f"SELECT {RULE_COLS} FROM alert_rules {where} ORDER BY id DESC",
            params,
        ).fetchall()
    return [_rule_dict(r) for r in rows]


def recent_log(kind=None, limit=LOG_LIMIT):
    where, params = ("", ())
    if kind:
        where, params = ("WHERE kind=?", (kind,))
    with storage.connect() as conn:
        rows = conn.execute(
            f"SELECT {LOG_COLS} FROM alert_log {where}"
            " ORDER BY id DESC LIMIT ?",
            params + (max(1, min(int(limit), 200)),),
        ).fetchall()
    return [_log_dict(r) for r in rows]


def create(payload):
    """Naya alert rule — email verify kiye bina nahi banta. Returns rule dict."""
    kind = str(payload.get("kind") or "").lower()
    if kind not in KINDS:
        raise ValueError("kind must be job or notice")
    keywords = str(payload.get("keywords") or "").strip()
    filter_value = str(payload.get("filter") or "").strip()
    recipient = str(payload.get("email") or "").strip().lower()
    if not keywords and not filter_value:
        raise ValueError("add at least one keyword or pick a category/section")
    if len(keywords) > 300 or len(filter_value) > 80:
        raise ValueError("keywords/filter too long")
    # Har rule ka recipient verified hona chahiye (code wala step).
    verify.require(recipient, payload.get("email_token"))
    with storage.connect() as conn:
        cur = conn.execute(
            "INSERT INTO alert_rules (kind, keywords, filter, email,"
            " created_at) VALUES (?,?,?,?,?)",
            (kind, keywords, filter_value, recipient, _now()),
        )
        rid = cur.lastrowid
        row = conn.execute(
            f"SELECT {RULE_COLS} FROM alert_rules WHERE id=?", (rid,)
        ).fetchone()
    return _rule_dict(row)


def delete(rule_id):
    """Rule hatao. Returns True agar mila."""
    with storage.connect() as conn:
        done = conn.execute(
            "DELETE FROM alert_rules WHERE id=?", (rule_id,)
        ).rowcount
    return done == 1


def _keyword_list(rule):
    return [k.strip().lower() for k in (rule["keywords"] or "").split(",")
            if k.strip()]


def matches(item, rule):
    """Item rule se match karta hai? (any-keyword OR + optional exact filter)."""
    if rule["filter"]:
        value = str(item.get("category") if rule["kind"] == "job"
                    else item.get("section") or "")
        if value.strip().lower() != rule["filter"].strip().lower():
            return False
    keywords = _keyword_list(rule)
    if not keywords:
        return True  # sirf category/section filter diya hai
    if rule["kind"] == "job":
        haystack = " ".join(str(item.get(f) or "") for f in
                            ("title", "category", "source", "quota_note"))
    else:
        haystack = " ".join(str(item.get(f) or "") for f in
                            ("title", "department", "section", "ref_no"))
        haystack += " " + " ".join(
            str(t) for t in (item.get("types") or []))
    haystack = haystack.lower()
    return any(k in haystack for k in keywords)


def _matched_keyword(item, rule):
    """Kaunsa keyword laga (email me dikhane ke liye)."""
    if rule["kind"] == "job":
        haystack = " ".join(str(item.get(f) or "") for f in
                            ("title", "category", "source", "quota_note"))
    else:
        haystack = " ".join(str(item.get(f) or "") for f in
                            ("title", "department", "section", "ref_no"))
        haystack += " " + " ".join(str(t) for t in (item.get("types") or []))
    haystack = haystack.lower()
    for keyword in _keyword_list(rule):
        if keyword in haystack:
            return keyword
    return rule["filter"] or ""


def _log(rule, item, matched, status, message):
    with storage.connect() as conn:
        conn.execute(
            "INSERT INTO alert_log"
            " (rule_id, kind, title, url, matched, status, message, created_at)"
            " VALUES (?,?,?,?,?,?,?,?)",
            (rule["id"], rule["kind"], str(item.get("title") or "")[:400],
             str(item.get("url") or item.get("primary_url") or "")[:1000],
             matched[:80], status, message[:300], _now()),
        )
        if status == "sent":
            conn.execute(
                "UPDATE alert_rules SET matches=matches+1, last_match_at=?"
                " WHERE id=?",
                (_now(), rule["id"]),
            )


def _already_sent(rule, item):
    """Ek rule ek hi item par dobara email na bheje."""
    url = str(item.get("url") or item.get("primary_url") or "")
    title = str(item.get("title") or "")
    with storage.connect() as conn:
        if url and conn.execute(
            "SELECT 1 FROM alert_log WHERE rule_id=? AND url=? LIMIT 1",
            (rule["id"], url),
        ).fetchone():
            return True
        return bool(title and conn.execute(
            "SELECT 1 FROM alert_log WHERE rule_id=? AND title=? LIMIT 1",
            (rule["id"], title),
        ).fetchone())


def _send(rule, item, matched, config):
    cfg = emailer.smtp_config(config)
    if not emailer.configured(cfg):
        _log(rule, item, matched, "skipped",
             "SMTP not configured (set .env + config.yaml)")
        return "skipped"
    title = str(item.get("title") or "")
    subject = f"\U0001f514 HireLoom alert: {title[:70]}"
    lines = [
        "A new match for your HireLoom alert rule:",
        "",
        f"Title: {title}",
    ]
    if rule["kind"] == "job":
        lines.append(f"Source: {item.get('source') or '-'}"
                     f" | Category: {item.get('category') or '-'}")
        if item.get("last_date"):
            lines.append(f"Apply by: {item['last_date']}")
    else:
        lines.append(f"Section: {item.get('section') or '-'}"
                     f" | Ref: {item.get('ref_no') or '-'}")
        if item.get("department"):
            lines.append(f"Department: {item['department']}")
    if matched:
        lines.append(f"Matched: {matched}")
    if rule["keywords"]:
        lines.append(f"Rule keywords: {rule['keywords']}")
    if rule["filter"]:
        lines.append(f"Rule filter: {rule['filter']}")
    url = str(item.get("url") or item.get("primary_url") or "")
    if url:
        lines.append(f"Link: {url}")
    lines += ["", "Manage alerts: site -> Alerts tab (this panel).",
              "", "— HireLoom Agent"]
    # Rule me apni email di ho to us par, warna configured default.
    recipient = (rule.get("email") or "").strip() or None
    ok, message = emailer.send(cfg, subject, "\n".join(lines), to=recipient)
    if ok:
        _log(rule, item, matched, "sent", message)
        return "sent"
    _log(rule, item, matched, "failed", message)
    return "failed"


def _fresh(item, rule):
    """Item rule banne se pehle ka to nahi (purani list par spam na ho)."""
    item_at = _parse_iso(item.get("first_seen"))
    rule_at = _parse_iso(rule["created_at"])
    if not item_at or not rule_at:
        return True
    return item_at >= rule_at


def check_jobs(config, jobs):
    """Naye jobs par sab job-rules check karo. Returns sent/skipped count."""
    rules = [r for r in list_rules("job") if r["enabled"]]
    if not rules or not jobs:
        return {"sent": 0, "matched": 0}
    sent = matched = 0
    for rule in rules:
        for job in jobs:
            if not _fresh(job, rule) or _already_sent(rule, job):
                continue
            if not matches(job, rule):
                continue
            matched += 1
            if _send(rule, job, _matched_keyword(job, rule), config) == "sent":
                sent += 1
    return {"sent": sent, "matched": matched}


def check_notices(config, payload):
    """Notices refresh ke baad nayi posts par notice-rules check karo."""
    rules = [r for r in list_rules("notice") if r["enabled"]]
    posts = (payload or {}).get("posts") or []
    if not rules or not posts:
        return {"sent": 0, "matched": 0}
    generated = str((payload or {}).get("generated_at") or "")
    # first_seen == generated_at matlab ye post is run me nayi mili.
    fresh = [p for p in posts if str(p.get("first_seen") or "") == generated]
    sent = matched = 0
    for rule in rules:
        for post in fresh:
            if not _fresh(post, rule) or _already_sent(rule, post):
                continue
            if not matches(post, rule):
                continue
            matched += 1
            if _send(rule, post, _matched_keyword(post, rule), config) == "sent":
                sent += 1
    return {"sent": sent, "matched": matched}
