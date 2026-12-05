"""
SQLite storage for jobs, runs, subscriptions and queued deliveries.
"""
import sqlite3
import hashlib
import os
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

DB_PATH = Path(os.environ.get("HIRELOOM_DB_PATH") or
               Path(__file__).parent / "data" / "bppra_tracker.db").resolve()

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY,
    source TEXT,
    title TEXT,
    url TEXT,
    category TEXT,
    posted_date TEXT,
    last_date TEXT,
    contact_person TEXT,
    contact_phone TEXT,
    contact_email TEXT,
    quota_note TEXT,
    first_seen TEXT,
    notified INTEGER DEFAULT 0,
    visible INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS runs (
    ran_at TEXT,
    new_jobs INTEGER,
    notified INTEGER,
    sources_ok TEXT,
    sources_failed TEXT
);
CREATE INDEX IF NOT EXISTS jobs_by_identity ON jobs(source, title, posted_date);
CREATE TABLE IF NOT EXISTS push_subscriptions (
    id TEXT PRIMARY KEY,
    endpoint TEXT NOT NULL,
    p256dh TEXT NOT NULL,
    auth TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS job_alerts (
    id INTEGER PRIMARY KEY,
    tag TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);
CREATE TABLE IF NOT EXISTS job_alert_items (
    alert_id INTEGER NOT NULL REFERENCES job_alerts(id),
    job_id TEXT NOT NULL REFERENCES jobs(id),
    PRIMARY KEY (alert_id, job_id)
);
CREATE TABLE IF NOT EXISTS alert_outbox (
    id INTEGER PRIMARY KEY,
    tag TEXT NOT NULL,
    channel TEXT NOT NULL,
    recipient TEXT NOT NULL DEFAULT '',
    payload TEXT NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
    due_at INTEGER NOT NULL DEFAULT 0,
    lease_until INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS alert_rules (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL,
    keywords TEXT NOT NULL DEFAULT '',
    filter TEXT NOT NULL DEFAULT '',
    email TEXT NOT NULL DEFAULT '',
    enabled INTEGER NOT NULL DEFAULT 1,
    matches INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    last_match_at TEXT
);
CREATE TABLE IF NOT EXISTS alert_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    rule_id INTEGER NOT NULL,
    kind TEXT NOT NULL,
    title TEXT NOT NULL,
    url TEXT NOT NULL DEFAULT '',
    matched TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'sent',
    message TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS alert_log_recent ON alert_log(kind, id);
CREATE TABLE IF NOT EXISTS subscribers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL UNIQUE,
    status TEXT NOT NULL DEFAULT 'active',
    source TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    unsubscribed_at TEXT
);
CREATE TABLE IF NOT EXISTS email_verifications (
    email TEXT PRIMARY KEY,
    code TEXT NOT NULL DEFAULT '',
    expires_at TEXT,
    attempts INTEGER NOT NULL DEFAULT 0,
    last_sent_at TEXT,
    token TEXT NOT NULL DEFAULT '',
    verified_at TEXT,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS alerts_due ON alert_outbox(due_at, lease_until);
"""


@contextmanager
def connect():
    conn = sqlite3.connect(DB_PATH, timeout=10)
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def initialize():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with connect() as conn:
        conn.executescript(SCHEMA)
        conn.execute("BEGIN IMMEDIATE")
        # Purana per-item reminders feature hata diya (ab alert rules).
        conn.execute("DROP TABLE IF EXISTS reminders")
        rule_cols = {row[1] for row in conn.execute("PRAGMA table_info(alert_rules)")}
        if rule_cols and "email" not in rule_cols:
            conn.execute("ALTER TABLE alert_rules ADD COLUMN email"
                         " TEXT NOT NULL DEFAULT ''")
        cols = {row[1] for row in conn.execute("PRAGMA table_info(jobs)")}
        if "contact_email" not in cols:
            conn.execute("ALTER TABLE jobs ADD COLUMN contact_email TEXT")
        if "visible" not in cols:
            conn.execute("ALTER TABLE jobs ADD COLUMN visible INTEGER NOT NULL DEFAULT 1")


def job_id(source: str, url: str, title: str, posted=None) -> str:
    raw = f"{source}|{url}|{title}|{posted or ''}"
    return hashlib.sha1(raw.encode("utf-8", "ignore")).hexdigest()[:16]


def lookup_job(conn, job, fallback_url=None, allow_link_refresh=False, vacancy_number=None):
    """Find an exact vacancy, or a single unambiguous listing-link upgrade."""
    source, title = job["source"], job["title"]
    posted = str(job.get("posted_date") or "")
    rows = conn.execute(
        "SELECT id, url, visible FROM jobs WHERE source=? AND title=? AND posted_date=?",
        (source, title, posted),
    ).fetchall()
    for row in rows:
        if row[0] == job["id"] or row[1] == job["url"]:
            return row
    if allow_link_refresh and len(rows) == 1:
        row = rows[0]
        if vacancy_number or (fallback_url and fallback_url in (job["url"], row[1])):
            return row
    return None


def refresh_job(conn, jid, job):
    conn.execute(
        """UPDATE jobs SET url=?, category=?, quota_note=?, visible=?,
             last_date=COALESCE(NULLIF(?, ''), last_date),
             contact_person=COALESCE(?, contact_person),
             contact_phone=COALESCE(?, contact_phone),
             contact_email=COALESCE(?, contact_email)
           WHERE id=?""",
        (job["url"], job["category"], job["quota_note"], job["visible"],
         str(job.get("last_date") or ""), job.get("contact_person"),
         job.get("contact_phone"), job.get("contact_email"), jid),
    )


def insert_job(conn, job):
    result = conn.execute(
        """INSERT INTO jobs (id, source, title, url, category, posted_date,
             last_date, contact_person, contact_phone, contact_email, quota_note,
             first_seen) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
           ON CONFLICT(id) DO NOTHING""",
        (job["id"], job["source"], job["title"], job["url"], job["category"],
         str(job.get("posted_date") or ""), str(job.get("last_date") or ""),
         job.get("contact_person"), job.get("contact_phone"),
         job.get("contact_email"), job["quota_note"],
         datetime.now().isoformat(timespec="microseconds")),
    )
    return result.rowcount == 1


def record_run(new_jobs: int, notified: int, ok: list, failed: list):
    with connect() as c:
        c.execute(
            "INSERT INTO runs (ran_at, new_jobs, notified, sources_ok,"
            " sources_failed) VALUES (?,?,?,?,?)",
            (datetime.now().isoformat(timespec="seconds"), new_jobs, notified,
             ",".join(ok), ",".join(failed)))


def recent_jobs(limit=20):
    with connect() as c:
        rows = c.execute(
            "SELECT title, source, category, posted_date, last_date,"
            " contact_person, contact_phone, url FROM jobs"
            " WHERE visible=1 ORDER BY first_seen DESC LIMIT ?", (limit,)).fetchall()
    return rows


def jobs_missing_contact(limit=50):
    """Jobs jinme phone ya email abhi nahi (enrich ke liye)."""
    cols = ("id", "source", "title", "url", "contact_person",
            "contact_phone", "contact_email")
    with connect() as c:
        rows = c.execute(
            f"SELECT {', '.join(cols)} FROM jobs"
            " WHERE visible=1 AND (contact_phone IS NULL OR contact_phone=''"
            "    OR contact_email IS NULL OR contact_email='')"
            " ORDER BY first_seen DESC LIMIT ?", (limit,)).fetchall()
    return [dict(zip(cols, r)) for r in rows]


def update_contact(jid: str, job: dict):
    """Sirf contact fields refresh (COALESCE - jo mila usse better)."""
    with connect() as c:
        c.execute(
            "UPDATE jobs SET contact_person=COALESCE(?, contact_person),"
            " contact_phone=COALESCE(?, contact_phone),"
            " contact_email=COALESCE(?, contact_email) WHERE id=?",
            (job.get("contact_person"), job.get("contact_phone"),
             job.get("contact_email"), jid))
