#!/usr/bin/env python3
"""Serve the HireLoom feed and receive browser push subscriptions."""
import json
import os
import sqlite3
import sys
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

import alerts
import verify
import storage
import subscribers
from main import load_config
from notify import emailer, web_push
from live_scraper import live_engine
import queue
from scraper.notices import fetch_notices, load_notices

HOST = os.environ.get("HIRELOOM_API_HOST", "0.0.0.0")
PORT = 8787
JOB_COLS = (
    "id", "source", "title", "url", "category", "posted_date",
    "last_date", "contact_person", "contact_phone", "contact_email",
    "quota_note", "first_seen", "notified",
)


def get_jobs(limit=100, after=None):
    try:
        limit = max(1, min(int(limit), 1000))
    except (ValueError, TypeError):
        limit = 500
    cols = ",".join(JOB_COLS)
    with storage.connect() as conn:
        if after:
            rows = conn.execute(
                f"SELECT {cols} FROM jobs WHERE visible=1 AND first_seen > ?"
                " ORDER BY first_seen, id",
                (after,),
            ).fetchall()
        else:
            rows = conn.execute(
                f"SELECT {cols} FROM jobs WHERE visible=1 ORDER BY first_seen DESC, id DESC LIMIT ?",
                (limit,),
            ).fetchall()
    return [dict(zip(JOB_COLS, row)) for row in rows]


VISIBLE_ALERT = """EXISTS (
    SELECT 1 FROM job_alert_items i JOIN jobs j ON j.id=i.job_id
    WHERE i.alert_id=a.id AND j.visible=1
)"""


def get_notifications(before=None, limit=20, read_through=0):
    limit = max(1, min(int(limit), 50))
    cursor = int(before) if before is not None else None
    if cursor is not None and not 0 < cursor <= 2**63 - 1:
        raise ValueError("Invalid notification cursor")
    read_through = int(read_through)
    if not 0 <= read_through <= 2**63 - 1:
        raise ValueError("Invalid read cursor")
    with storage.connect() as conn:
        conn.execute("BEGIN")
        unread_count, latest_unread_id = conn.execute(
            f"SELECT COUNT(*), COALESCE(MAX(a.id), 0) FROM job_alerts a WHERE a.id > ? AND {VISIBLE_ALERT}",
            (read_through,),
        ).fetchone()
        rows = conn.execute(
            f"""WITH page AS (
                   SELECT a.id, a.title, a.body, a.created_at FROM job_alerts a
                   WHERE (? IS NULL OR a.id < ?) AND {VISIBLE_ALERT}
                   ORDER BY a.id DESC LIMIT ?
               )
               SELECT p.id, p.title, p.body, p.created_at, j.title, j.url, j.quota_note
               FROM page p JOIN job_alert_items i ON i.alert_id=p.id
               JOIN jobs j ON j.id=i.job_id AND j.visible=1
               ORDER BY p.id DESC, j.title, j.id""", (cursor, cursor, limit + 1),
        ).fetchall()
    alerts = {}
    for identifier, title, body, created_at, job_title, url, quota in rows:
        if identifier not in alerts:
            alerts[identifier] = {"id": identifier, "title": title, "body": body,
                                  "created_at": created_at, "jobs": []}
        alerts[identifier]["jobs"].append({"title": job_title, "url": url, "quota_note": quota})
    items = list(alerts.values())
    return {"alerts": items[:limit], "next_before": items[limit - 1]["id"] if len(items) > limit else None,
            "unread_count": unread_count, "latest_unread_id": latest_unread_id}


def get_status():
    with storage.connect() as conn:
        total, notified = conn.execute(
            "SELECT COUNT(*), COUNT(CASE WHEN notified=1 THEN 1 END) FROM jobs WHERE visible=1"
        ).fetchone()
        row = conn.execute(
            "SELECT ran_at, new_jobs, notified, sources_ok, sources_failed"
            " FROM runs ORDER BY ran_at DESC, rowid DESC LIMIT 1"
        ).fetchone()
    last_run = None
    if row:
        last_run = {
            "ran_at": row[0], "new_jobs": row[1], "notified": row[2],
            "sources_ok": [source for source in (row[3] or "").split(",") if source],
            "sources_failed": [source for source in (row[4] or "").split(",") if source],
        }
    return {"jobs_total": total, "notified_total": notified, "last_run": last_run,
            "server_time": datetime.now(timezone.utc).isoformat(timespec="seconds")}


def get_notices(limit=500):
    try:
        limit = max(1, min(int(limit), 1000))
    except (ValueError, TypeError):
        limit = 500
    payload = load_notices()
    posts = payload.get("posts", [])
    payload["posts"] = posts[:limit]
    payload["count"] = len(payload["posts"])
    payload["total"] = len(posts)
    return payload


def push_public_key():
    config = load_config().get("notifications") or {}
    return web_push.public_key() if (config.get("web_push") or {}).get("enabled") else None


def get_alerts(kind=None):
    rules = alerts.list_rules(kind)
    log = alerts.recent_log(kind)
    cfg = emailer.smtp_config(load_config())
    return {"rules": rules, "log": log, "count": len(rules),
            "email_configured": emailer.configured(cfg),
            "email_to": cfg["to"] if emailer.configured(cfg) else ""}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def _route(self):
        url = urlsplit(self.path)
        path = url.path.removeprefix("/api") if url.path.startswith("/api/") else url.path
        return path, parse_qs(url.query)

    def _origin(self):
        origin = self.headers.get("Origin")
        if not origin:
            return None
        if origin == os.environ.get("HIRELOOM_WEB_ORIGIN", "").rstrip("/"):
            return origin
        url = urlsplit(origin)
        if (url.scheme in ("https", "http") and url.netloc == self.headers.get("Host")
                and not (url.path or url.query or url.fragment)):
            return origin
        return None

    def _send(self, code, payload, *, push=False):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        origin = self._origin() if push else "*"
        if origin:
            self.send_header("Access-Control-Allow-Origin", origin)
        if push:
            self.send_header("Vary", "Origin")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        path, _ = self._route()
        push = path.startswith("/push/")
        origin = self._origin() if push else "*"
        if not origin:
            self._send(403, {"error": "Origin not allowed"}, push=True)
            return
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", origin)
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        if push:
            self.send_header("Vary", "Origin")
        self.end_headers()

    def _handle_scrape_stream(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "keep-alive")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()

        init_data = json.dumps(live_engine.get_state(), ensure_ascii=False)
        self.wfile.write(f"event: init\ndata: {init_data}\n\n".encode("utf-8"))
        self.wfile.flush()

        q = live_engine.subscribe()
        try:
            while True:
                try:
                    event, data = q.get(timeout=15)
                    payload = json.dumps(data, ensure_ascii=False)
                    self.wfile.write(f"event: {event}\ndata: {payload}\n\n".encode("utf-8"))
                    self.wfile.flush()
                except queue.Empty:
                    self.wfile.write(b": ping\n\n")
                    self.wfile.flush()
        except (ConnectionResetError, BrokenPipeError, OSError):
            pass
        finally:
            live_engine.unsubscribe(q)

    def do_GET(self):
        path, query = self._route()
        push = path.startswith("/push/")
        try:
            if path == "/":
                self._send(200, {"name": "HireLoom API", "endpoints": ["/jobs", "/jobs/after", "/notices", "/alerts", "/subscribers", "/status", "/notifications", "/scrape/status", "/scrape/stream"]})
            elif path == "/jobs":
                jobs = get_jobs(query.get("limit", [100])[0])
                self._send(200, {"jobs": jobs, "count": len(jobs)})
            elif path == "/jobs/after":
                if not query.get("ts"):
                    self._send(400, {"error": "ts parameter required"})
                    return
                jobs = get_jobs(after=query["ts"][0])
                self._send(200, {"jobs": jobs, "count": len(jobs)})
            elif path == "/notifications":
                self._send(200, get_notifications(before=query.get("before", [None])[0],
                                                  limit=query.get("limit", [20])[0],
                                                  read_through=query.get("read_through", [0])[0]))
            elif path == "/notices":
                self._send(200, get_notices(query.get("limit", [500])[0]))
            elif path == "/alerts":
                self._send(200, get_alerts(query.get("kind", [None])[0]))
            elif path == "/subscribers":
                items = subscribers.list_subscribers()
                cfg = emailer.smtp_config(load_config())
                self._send(200, {
                    "subscribers": items,
                    "count": len(items),
                    "active": sum(1 for s in items if s["status"] == "active"),
                    "email_configured": emailer.configured(cfg),
                })
            elif path == "/status":
                self._send(200, get_status())
            elif path == "/scrape/status":
                self._send(200, live_engine.get_state())
            elif path == "/scrape/stream":
                self._handle_scrape_stream()
                return
            elif path == "/push/config":
                key = push_public_key()
                self._send(200, {"enabled": bool(key), "publicKey": key}, push=True)
            else:
                self._send(404, {"error": "not found"}, push=push)
        except ValueError:
            self._send(400, {"error": "Invalid query parameter"}, push=push)
        except (OSError, sqlite3.Error):
            self._send(503, {"error": "Service temporarily unavailable"}, push=push)

    def do_POST(self):
        path, _ = self._route()
        if path == "/scrape/start":
            ok, msg = live_engine.start()
            self._send(200, {"ok": ok, "message": msg, "state": live_engine.get_state()})
            return
        if path == "/notices/refresh":
            try:
                config = load_config()
                result = fetch_notices()
                # Nayi notices par notice-alert rules bhi check.
                try:
                    checked = alerts.check_notices(config, result)
                    if checked["matched"]:
                        print(f"[alerts] notices: {checked['matched']} matched,"
                              f" {checked['sent']} emailed")
                except Exception as error:  # noqa: BLE001 - refresh fail na ho
                    print(f"[alerts] notices check fail: {error}")
                self._send(200, {"ok": True, "count": result["count"],
                                 "generated_at": result["generated_at"]})
            except Exception as error:  # noqa: BLE001
                self._send(503, {"ok": False, "error": str(error)})
            return
        if path in ("/alerts", "/alerts/delete", "/alerts/verify/send",
                    "/alerts/verify/check", "/subscribe", "/unsubscribe"):
            try:
                length = int(self.headers.get("Content-Length", 0))
                if not (0 < length <= 4096) or self.headers.get_content_type() != "application/json":
                    self._send(400, {"error": "Expected a JSON object"})
                    return
                payload = json.loads(self.rfile.read(length))
                if not isinstance(payload, dict):
                    raise ValueError("Expected a JSON object")
                config = load_config()
                if path == "/alerts/verify/send":
                    self._send(200, verify.request_code(
                        config, payload.get("email")))
                elif path == "/alerts/verify/check":
                    self._send(200, verify.confirm(
                        payload.get("email"), payload.get("code")))
                elif path == "/alerts":
                    rule = alerts.create(payload)
                    self._send(200, {"ok": True, "rule": rule})
                elif path == "/subscribe":
                    result = subscribers.subscribe(payload, config)
                    self._send(200, result)
                elif path == "/unsubscribe":
                    self._send(200, {"ok": subscribers.unsubscribe(payload)})
                else:
                    rid = payload.get("id")
                    if not isinstance(rid, int):
                        raise ValueError("id (integer) required")
                    # Delete se pehle rule ka email yaad rakho — agar uska
                    # koi aur rule nahi bacha to email bhi DB se forget ho.
                    with storage.connect() as conn:
                        row = conn.execute(
                            "SELECT email FROM alert_rules WHERE id=?",
                            (rid,),
                        ).fetchone()
                    if alerts.delete(rid):
                        email = str((row[0] if row else "") or "").strip()
                        if email:
                            with storage.connect() as conn:
                                still = conn.execute(
                                    "SELECT 1 FROM alert_rules"
                                    " WHERE email=? LIMIT 1",
                                    (email.lower(),),
                                ).fetchone()
                            if not still:
                                verify.forget(email)
                        self._send(200, {"ok": True})
                    else:
                        self._send(409, {"ok": False,
                                         "error": "alert rule not found"})
            except ValueError as error:
                self._send(400, {"error": str(error)})
            except (OSError, sqlite3.Error):
                self._send(503, {"error": "Service temporarily unavailable"})
            return
        if path not in ("/push/subscribe", "/push/unsubscribe"):
            self._send(404, {"error": "not found"})
            return
        if not self._origin():
            self._send(403, {"error": "Origin not allowed"}, push=True)
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
            if not (0 < length <= 4096) or self.headers.get_content_type() != "application/json":
                self._send(400, {"error": "Expected a JSON subscription"}, push=True)
                return
            payload = json.loads(self.rfile.read(length))
            if not isinstance(payload, dict):
                raise ValueError("Expected a JSON object")
            if path == "/push/subscribe":
                if not push_public_key():
                    self._send(503, {"error": "Web Push is not configured"}, push=True)
                    return
                web_push.register(payload)
            else:
                web_push.unregister(payload)
            self._send(200, {"ok": True}, push=True)
        except ValueError as error:
            self._send(400, {"error": str(error)}, push=True)
        except (OSError, sqlite3.Error):
            self._send(503, {"error": "Service temporarily unavailable"}, push=True)


class HireLoomServer(ThreadingHTTPServer):
    """ThreadingHTTPServer that stays quiet when clients hang up mid-request."""

    def handle_error(self, request, client_address):
        # Browsers, the Vite dev proxy and AbortController cancels drop
        # in-flight connections all the time (WinError 10053 / 10054).
        # That is the client hanging up, not a server fault, so the full
        # traceback is noise. Any other exception still prints normally.
        if isinstance(sys.exc_info()[1], (
            ConnectionAbortedError,
            ConnectionResetError,
            BrokenPipeError,
            TimeoutError,
        )):
            return
        super().handle_error(request, client_address)


def main():
    storage.initialize()
    print(f"HireLoom API -> http://localhost:{PORT}/jobs")
    print(f"Database    -> {storage.DB_PATH}")
    server = HireLoomServer((HOST, PORT), Handler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nHireLoom API stopped (Ctrl+C).")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
