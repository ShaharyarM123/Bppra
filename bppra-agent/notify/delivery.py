"""Save per-channel deliveries and retry failures on later agent runs."""
import hashlib
import json
import time

import storage
from . import web_push
from .desktop import send_desktop
from .mobile import send_ntfy


def enabled_channels(config):
    channels = {}
    if config.get("desktop", True):
        channels["desktop"] = {}
    ntfy = config.get("ntfy") or {}
    if ntfy.get("enabled") and ntfy.get("topic"):
        channels["ntfy"] = ntfy
    whatsapp = config.get("whatsapp") or {}
    if whatsapp.get("enabled") and whatsapp.get("group_name"):
        channels["whatsapp"] = whatsapp
    if (config.get("web_push") or {}).get("enabled"):
        channels["web_push"] = {}
    return channels


def enqueue(conn, jobs, config, format_message):
    channels = enabled_channels(config)
    if not jobs:
        return
    cap = max(1, int(config.get("max_per_run", 8)))
    if len(jobs) > cap:
        
        unknown = sum(job["quota_note"] == "Quota verify karein" for job in jobs)
        message = f"{len(jobs)} nayi jobs mili. Poori list HireLoom par dekhein."
        if unknown:
            message += f" {unknown} jobs: Quota verify karein."
        alerts = [(jobs, "HireLoom - Jobs Summary", message, message)]
    else:
        alerts = []
        for job in jobs:
            public_lines = [job["source"]]
            if job.get("last_date"):
                public_lines.append(f"Last date: {job['last_date']}")
            public_lines.append(job["quota_note"])
            alerts.append(([job], job["title"], format_message(job), " | ".join(public_lines)))

    for matches, title, message, public_message in alerts:
        ids = [job["id"] for job in matches]
        tag = hashlib.sha256("|".join(ids).encode("ascii")).hexdigest()[:32]
        url = "/#jobs" if len(ids) > 1 else "/#job-" + ids[0]
        payload = json.dumps({
            "job_ids": ids,
            "title": title[:110],
            "message": message,
            "public": {"title": title[:110], "body": public_message[:320], "tag": tag, "url": url},
        })
        # Keep one public inbox entry regardless of delivery retries or subscriptions.
        conn.execute(
            "INSERT INTO job_alerts (tag, title, body) VALUES (?, ?, ?) ON CONFLICT(tag) DO NOTHING",
            (tag, title, public_message),
        )
        alert_id = conn.execute("SELECT id FROM job_alerts WHERE tag=?", (tag,)).fetchone()[0]
        conn.executemany(
            "INSERT OR IGNORE INTO job_alert_items (alert_id, job_id) VALUES (?, ?)",
            [(alert_id, jid) for jid in ids],
        )
        for channel in channels:
            if channel == "web_push":
                conn.execute(
                    """INSERT INTO alert_outbox (tag, channel, recipient, payload)
                       SELECT ?, ?, id, ? FROM push_subscriptions""",
                    (tag, channel, payload),
                )
            else:
                conn.execute("INSERT INTO alert_outbox (tag, channel, payload) VALUES (?, ?, ?)",
                             (tag, channel, payload))


def _claim():
    now = int(time.time())
    with storage.connect() as conn:
        cursor = conn.execute(
            """UPDATE alert_outbox SET lease_until=?, attempts=attempts+1
               WHERE id=(SELECT id FROM alert_outbox WHERE due_at<=? AND lease_until<=?
                         ORDER BY due_at, id LIMIT 1)
               RETURNING id, tag, channel, recipient, payload, attempts""",
            (now + 900, now, now),
        )
        rows = cursor.fetchall()
        return rows[0] if rows else None


def _send(channel, settings, recipient, payload, tag):
    title, message = payload["title"], payload["message"]
    if channel == "web_push":
        return web_push.send(recipient, payload["public"], tag)
    if channel == "desktop":
        sent = send_desktop(title, message)
    elif channel == "ntfy":
        sent = send_ntfy(settings.get("server", "https://ntfy.sh"), settings["topic"], title, message)
    else:
        from .whatsapp import send_whatsapp
        sent = send_whatsapp(settings.get("profile_dir", "wa_profile"), settings["group_name"], message)
    return "sent" if sent else "retry"


def drain(config, limit=500):
    channels = enabled_channels(config)
    delivered = set()
    for _ in range(limit):
        row = _claim()
        if row is None:
            break
        identifier, tag, channel, recipient, raw, attempts = row
        payload = json.loads(raw)
        try:
            outcome = _send(channel, channels[channel], recipient, payload, tag) if channel in channels else "discard"
        except Exception as error:
            print(f"  [alert] {channel}: {type(error).__name__}")
            outcome = "retry"

        with storage.connect() as conn:
            if outcome == "sent":
                conn.executemany("UPDATE jobs SET notified=1 WHERE id=?",
                                 [(jid,) for jid in payload["job_ids"]])
                delivered.add(tag)
            if outcome == "retry" and attempts < 5:
                print(f"  [alert] {channel}: delivery pending (attempt {attempts}/5)")
                conn.execute(
                    "UPDATE alert_outbox SET due_at=?, lease_until=0 WHERE id=?",
                    (int(time.time()) + 60 * 2 ** (attempts - 1), identifier),
                )
            else:
                if outcome == "retry":
                    print(f"  [alert] {channel}: delivery failed after {attempts} attempts")
                conn.execute("DELETE FROM alert_outbox WHERE id=?", (identifier,))
    return len(delivered)
