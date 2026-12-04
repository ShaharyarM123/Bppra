"""
Live agent scraping manager:
Runs scrapers in background, provides real-time SSE stream, status polling,
and saves newly discovered jobs into SQLite database immediately.
"""
import json
import queue
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

import filters
import storage
from scraper import bppra, gov
from scraper.extractor import extract_contact
from scraper.enrich import enrich_job

BASE = Path(__file__).resolve().parent


def now_time():
    return datetime.now().strftime("%H:%M:%S")


class LiveScraper:
    def __init__(self):
        self.lock = threading.Lock()
        self.is_running = False
        self.thread = None
        self.logs = []
        self.jobs = []
        self.new_count = 0
        self.subscribers = []
        self.started_at = None
        self.finished_at = None
        self.sources = {
            "FPSC": {"name": "FPSC (Federal)", "status": "pending", "count": 0, "error": None},
            "PPSC": {"name": "PPSC (Punjab)", "status": "pending", "count": 0, "error": None},
            "BPSC": {"name": "BPSC (Balochistan)", "status": "pending", "count": 0, "error": None},
            "KPPSC": {"name": "KPPSC (Khyber Pakhtunkhwa)", "status": "pending", "count": 0, "error": None},
            "JobsCenter": {"name": "JobsCenter (BPPRA)", "status": "pending", "count": 0, "error": None},
            "BPPRA-Official": {"name": "BPPRA Official Portal", "status": "pending", "count": 0, "error": None},
            "GoogleNews": {"name": "Google News RSS", "status": "pending", "count": 0, "error": None},
            "WebSearch": {"name": "DuckDuckGo Web Search", "status": "pending", "count": 0, "error": None},
        }

    def subscribe(self):
        q = queue.Queue(maxsize=100)
        with self.lock:
            self.subscribers.append(q)
        return q

    def unsubscribe(self, q):
        with self.lock:
            if q in self.subscribers:
                self.subscribers.remove(q)

    def broadcast(self, event, data):
        with self.lock:
            dead = []
            for q in self.subscribers:
                try:
                    q.put_nowait((event, data))
                except queue.Full:
                    dead.append(q)
            for d in dead:
                if d in self.subscribers:
                    self.subscribers.remove(d)

    def add_log(self, text, log_type="info"):
        item = {
            "id": len(self.logs) + 1,
            "time": now_time(),
            "text": text,
            "type": log_type,
        }
        self.logs.append(item)
        if len(self.logs) > 300:
            self.logs.pop(0)
        self.broadcast("log", item)

    def get_stats(self):
        with storage.connect() as conn:
            total_db = conn.execute("SELECT COUNT(*) FROM jobs WHERE visible=1").fetchone()[0]
        return {
            "is_running": self.is_running,
            "total_in_db": total_db,
            "session_scraped": len(self.jobs),
            "new_saved": self.new_count,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
        }

    def get_state(self):
        return {
            "stats": self.get_stats(),
            "sources": self.sources,
            "logs": self.logs[-100:],
            "jobs": self.jobs,
        }

    def start(self):
        with self.lock:
            if self.is_running:
                return False, "Scraping already in progress"
            self.is_running = True
            self.started_at = datetime.now(timezone.utc).isoformat()
            self.finished_at = None
            self.logs = []
            self.jobs = []
            self.new_count = 0
            for k in self.sources:
                self.sources[k]["status"] = "pending"
                self.sources[k]["count"] = 0
                self.sources[k]["error"] = None

            self.thread = threading.Thread(target=self._worker, daemon=True)
            self.thread.start()
            return True, "Scraping started"

    def _worker(self):
        import yaml
        from main import LISTING_URLS, find_existing
        import alerts

        try:
            with open(BASE / "config.yaml", encoding="utf-8") as f:
                cfg = yaml.safe_load(f)
        except Exception:
            cfg = {}

        filter_cfg = cfg.get("filters", {})
        categories = cfg.get("categories", {})
        from_date, to_date = filters.date_window(filter_cfg)
        new_jobs_found = []

        self.add_log("🚀 Agent initiated: Starting live scrape across government & BPPRA portals...", "info")
        self.broadcast("start", {"started_at": self.started_at})

        source_list = [
            ("FPSC", gov.fetch_fpsc),
            ("PPSC", gov.fetch_ppsc),
            ("BPSC", gov.fetch_bpsc),
            ("KPPSC", gov.fetch_kppsc),
            ("JobsCenter", bppra.fetch_jobscenter),
            ("BPPRA-Official", bppra.fetch_bppra_official),
            ("GoogleNews", bppra.fetch_google_news),
            ("WebSearch", bppra.fetch_web_search),
        ]

        fpsc_raw = []

        for source_key, fetch_fn in source_list:
            source_info = self.sources.get(source_key, {})
            source_name = source_info.get("name", source_key)
            self.sources[source_key]["status"] = "running"
            self.broadcast("source_update", {"source": source_key, "data": self.sources[source_key]})
            self.add_log(f"🔍 Connecting to {source_name}...", "info")

            items = []
            try:
                raw_items = fetch_fn()
                if raw_items is None:
                    raise RuntimeError("Max retries exceeded without response")
                items = raw_items or []
                if source_key == "FPSC":
                    fpsc_raw = items
            except Exception as e:
                err_msg = str(e)
                self.sources[source_key]["status"] = "failed"
                self.sources[source_key]["error"] = err_msg
                self.broadcast("source_update", {"source": source_key, "data": self.sources[source_key]})
                self.add_log(f"⚠️ {source_name}: {err_msg}", "fail")
                continue

            # Process each found item
            found_this_source = 0
            for raw_job in items:
                title = (raw_job.get("title") or "").strip()
                if not title:
                    continue
                job = {
                    **raw_job,
                    "title": title,
                    "source": raw_job.get("source") or source_key,
                    "url": raw_job.get("url") or "",
                }
                job["id"] = storage.job_id(job["source"], job["url"], title, job.get("posted_date"))
                quota = (job.get("extra") or {}).get("quota_blob") or ""
                text = "\n".join((title, job.get("summary") or "", quota))
                job["visible"], job["quota_note"] = filters.eligible_for_balochistan(text, filter_cfg)
                job["in_date_range"] = filters.in_date_range(job.get("posted_date"), job.get("last_date"), from_date, to_date)
                job["category"] = filters.match_category(title, categories)
                if job["category"] == "Other":
                    job["category"] = filters.match_category(text, categories)
                for key, value in extract_contact(text).items():
                    job[key] = job.get(key) or value

                job["allow_link_refresh"] = True

                # Save to database
                is_new = False
                with storage.connect() as conn:
                    conn.execute("BEGIN IMMEDIATE")
                    prev = find_existing(conn, job)
                    if prev:
                        if job["url"] == LISTING_URLS.get(job["source"]):
                            job["url"] = prev[1]
                        storage.refresh_job(conn, prev[0], job)
                    elif job["visible"] and job["in_date_range"]:
                        if storage.insert_job(conn, job):
                            is_new = True
                            self.new_count += 1

                found_this_source += 1
                job_clean = {
                    "id": job["id"],
                    "source": job["source"],
                    "title": job["title"],
                    "url": job["url"],
                    "category": job["category"],
                    "posted_date": job.get("posted_date"),
                    "last_date": job.get("last_date"),
                    "contact_person": job.get("contact_person"),
                    "contact_phone": job.get("contact_phone"),
                    "contact_email": job.get("contact_email"),
                    "quota_note": job.get("quota_note"),
                    "is_new": is_new,
                }
                self.jobs.append(job_clean)
                self.broadcast("job_found", job_clean)
                if is_new:
                    new_jobs_found.append(job_clean)

            self.sources[source_key]["status"] = "completed"
            self.sources[source_key]["count"] = found_this_source
            self.broadcast("source_update", {"source": source_key, "data": self.sources[source_key]})
            self.add_log(f"✅ {source_name}: Scraped {found_this_source} items successfully.", "ok")

        # Finished all
        self.finished_at = datetime.now(timezone.utc).isoformat()
        self.is_running = False
        # Naye jobs par keyword alert rules (site ke Alerts tab se).
        if new_jobs_found:
            try:
                checked = alerts.check_jobs(cfg, new_jobs_found)
                if checked["matched"]:
                    self.add_log(f"🔔 Alerts: {checked['matched']} matched, {checked['sent']} emailed.", "ok")
            except Exception as e:  # noqa: BLE001 - scrape fail na ho
                self.add_log(f"🔔 Alerts failed: {e}", "fail")
        summary = self.get_stats()
        self.add_log(f"🎉 Scraping cycle finished! {len(self.jobs)} items found, {self.new_count} newly added. Total DB jobs: {summary['total_in_db']}", "ok")
        self.broadcast("complete", summary)


# Singleton instance
live_engine = LiveScraper()
