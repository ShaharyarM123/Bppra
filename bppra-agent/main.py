#!/usr/bin/env python3
"""
BPPRA + Government Jobs Tracker - Main Orchestrator
  - Sab sources se data (har source uniform 3 retries)
  - Filters: date range, category, Balochistan eligibility (quota)
  - SQLite dedup -> sirf nayi job par notification
  - Desktop popup + ntfy mobile push + WhatsApp group (optional)
"""
import argparse
import sys
import time
from collections import Counter
from datetime import date
from pathlib import Path

try:
    if sys.stdout:  # pythonw (scheduler) me stdout None hota hai
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

import yaml

import alerts
import filters
import storage
import subscribers
from scraper import bppra, gov, notices
from scraper.enrich import enrich_job
from scraper.extractor import extract_contact
from scraper.retry import set_policy
from notify import delivery

BASE = Path(__file__).resolve().parent


def load_config():
    with open(f"{BASE}/config.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def collect(cfg) -> tuple:
    """Har source se jobs. Returns (jobs, ok_sources, failed_sources)."""
    src = cfg.get("sources", {})
    jobs, ok, failed = [], [], []

    # chain: FPSC se NJP ids nikal kar NJP detail bhi fetch
    fpsc_jobs = []
    if src.get("fpsc"):
        try:
            fpsc_jobs = gov.fetch_fpsc()
            if fpsc_jobs is None:
                raise RuntimeError("3 tries me succeed nahi")
            jobs.extend(fpsc_jobs)
            ok.append("FPSC")
            print(f"  [OK] FPSC: {len(fpsc_jobs)} items")
        except Exception as e:
            failed.append("FPSC")
            print(f"  [FAIL] FPSC: {e}")

    if src.get("njp"):
        try:
            njp_ids = []
            for j in fpsc_jobs:
                njp_ids.extend((j.get("extra") or {}).get("njp_ids") or [])
            if not njp_ids:
                raise RuntimeError("FPSC se koi NJP ID nahi mili")
            njp_jobs = gov.fetch_njp(njp_ids)
            if njp_jobs is None:
                raise RuntimeError("3 tries me succeed nahi")
            jobs.extend(njp_jobs)
            ok.append("NJP")
            print(f"  [OK] NJP: {len(njp_jobs)} items")
        except Exception as e:
            failed.append("NJP")
            print(f"  [FAIL] NJP: {e}")

    simple_sources = [
        ("PPSC", gov.fetch_ppsc, src.get("ppsc")),
        ("BPSC", gov.fetch_bpsc, src.get("bpsc")),
        ("KPPSC", gov.fetch_kppsc, src.get("kppsc")),
        ("BPPRA-Official", bppra.fetch_bppra_official, src.get("bppra_official")),
        ("JobsCenter", bppra.fetch_jobscenter, src.get("jobscenter")),
        ("GoogleNews", bppra.fetch_google_news, src.get("google_news")),
        ("WebSearch", bppra.fetch_web_search, src.get("web_search")),
    ]
    for name, fn, enabled in simple_sources:
        if not enabled:
            continue
        try:
            got = fn()
            if got is None:
                # retry decorator ne 3 tries me fail hone par None diya
                raise RuntimeError("3 tries me succeed nahi")
            jobs.extend(got)
            ok.append(name)
            print(f"  [OK] {name}: {len(got)} items")
        except Exception as e:
            failed.append(name)
            print(f"  [FAIL] {name}: {e}")

    return jobs, ok, failed


LISTING_URLS = {
    "PPSC": "https://ppsc.gop.pk/Jobs.aspx",
    "BPSC": "https://bpsc.gob.pk/BPSC/pages?jobs",
    "KPPSC": "https://kppsc.gov.pk/",
}


def prepare_jobs(cfg, jobs):
    filter_cfg = cfg.get("filters", {})
    categories = cfg.get("categories", {})
    from_date, to_date = filters.date_window(filter_cfg)
    print(f"  Date window: {from_date} -> {to_date}"
          f" | Balochistan-eligible-only: {filter_cfg.get('balochistan_eligible_only')}")
    prepared = {}
    for job in jobs:
        title = (job.get("title") or "").strip()
        if not title:
            continue
        job = {
            **job, "title": title, "source": job.get("source") or "",
            "url": job.get("url") or "",
        }
        job["id"] = storage.job_id(job["source"], job["url"], title, job.get("posted_date"))
        if job["id"] in prepared:
            continue
        quota = (job.get("extra") or {}).get("quota_blob") or ""
        text = "\n".join((title, job.get("summary") or "", quota))
        job["visible"], job["quota_note"] = filters.eligible_for_balochistan(text, filter_cfg)
        job["in_date_range"] = filters.in_date_range(
            job.get("posted_date"), job.get("last_date"), from_date, to_date)
        job["category"] = filters.match_category(title, categories)
        if job["category"] == "Other":
            job["category"] = filters.match_category(text, categories)
        for key, value in extract_contact(text).items():
            job[key] = job.get(key) or value
        prepared[job["id"]] = job

    identities = Counter((job["source"], job["title"], job.get("posted_date"))
                         for job in prepared.values())
    for job in prepared.values():
        job["allow_link_refresh"] = identities[
            job["source"], job["title"], job.get("posted_date")] == 1
    return prepared.values()


def find_existing(conn, job):
    vacancy_number = (job.get("extra") or {}).get("vacancy_number")
    return storage.lookup_job(conn, job, LISTING_URLS.get(job["source"]),
                              job["allow_link_refresh"], vacancy_number)


def process(cfg, jobs) -> tuple:
    """Apply eligibility, save distinct jobs, and deliver queued alerts."""
    prepared = prepare_jobs(cfg, jobs)
    ncfg = cfg.get("notifications") or {}
    cap = max(0, int(cfg.get("enrich_max_per_run", 12)))

    # Avoid holding SQLite's write lock during detail-page downloads.
    if cap:
        with storage.connect() as conn:
            needs_details = []
            for job in prepared:
                if not job["visible"] or not job["in_date_range"]:
                    continue
                previous = find_existing(conn, job)
                if not previous or (job["url"] != previous[1]
                                    and job["url"] != LISTING_URLS.get(job["source"])):
                    needs_details.append(job)
        for job in needs_details[:cap]:
            enrich_job(job)

    new_jobs = []
    with storage.connect() as conn:
        conn.execute("BEGIN IMMEDIATE")
        baseline_only = (not cfg.get("notify_on_first_run", False)
                         and conn.execute("SELECT 1 FROM jobs LIMIT 1").fetchone() is None)
        for job in prepared:
            previous = find_existing(conn, job)
            if previous:
                if job["url"] == LISTING_URLS.get(job["source"]):
                    job["url"] = previous[1]
                storage.refresh_job(conn, previous[0], job)
            elif job["visible"] and job["in_date_range"] and storage.insert_job(conn, job):
                new_jobs.append(job)

        if not baseline_only:
            delivery.enqueue(conn, new_jobs, ncfg, format_message)
    if baseline_only and new_jobs:
        print(f"  [BASELINE] {len(new_jobs)} existing jobs saved without alerts.")
    return new_jobs, delivery.drain(ncfg)


def format_message(j: dict) -> str:
    lines = [
        f"NEW: {j['title']}",
        f"Source: {j['source']} | Category: {j.get('category', 'Other')}",
    ]
    if j.get("posted_date"):
        lines.append(f"Posted: {j['posted_date']}")
    if j.get("last_date"):
        lines.append(f"Last Date: {j['last_date']}")
    if j.get("contact_person") or j.get("contact_phone"):
        who = j.get("contact_person") or "-"
        num = j.get("contact_phone") or "-"
        lines.append(f"Contact: {who} | {num}")
    if j.get("contact_email"):
        lines.append(f"Email: {j['contact_email']}")
    if j.get("quota_note"):
        lines.append(f"Quota: {j['quota_note']}")
    if j.get("url"):
        lines.append(j["url"])
    return "\n".join(lines)


def run_once(cfg) -> tuple:
    """Ek full check run. Returns (new_jobs, notified, failed)."""
    print(f"\n=== BPPRA + Gov Jobs Tracker | {date.today()} ===")
    print("Sources check ho rahi hain...\n")
    t0 = time.time()
    jobs, ok, failed = collect(cfg)

    # Refresh the separate BPPRA notices URL feed (JSON, no SQLite job rows).
    try:
        notice_data = notices.fetch_notices()
        ok.append("BPPRA-Notices")
        print(f"  [OK] BPPRA-Notices: {notice_data['count']} tender/notice posts")
        if notice_data.get("sections_failed"):
            print(f"       cached sections: {', '.join(notice_data['sections_failed'])}")
        # Nayi notices par notice-alert rules (site ke Alerts tab se).
        try:
            checked = alerts.check_notices(cfg, notice_data)
            if checked["matched"]:
                print(f"  [ALERTS] notices: {checked['matched']} matched,"
                      f" {checked['sent']} emailed")
        except Exception as e:  # noqa: BLE001 - alert fail ho to run na ruke
            print(f"  [ALERTS] notices fail: {e}")
    except Exception as e:
        failed.append("BPPRA-Notices")
        print(f"  [FAIL] BPPRA-Notices: {e}")

    print(f"\nTotal collected: {len(jobs)} | OK: {len(ok)} | Failed: {len(failed)}")

    print("\nFilter + dedup + notify...")
    new_jobs, notified = process(cfg, jobs)
    storage.record_run(len(new_jobs), notified, ok, failed)
    print(f"\nNayi jobs: {len(new_jobs)} | Notifications: {notified} "
          f"| Time: {time.time()-t0:.1f}s")
    # Email subscribers ko digest (SMTP configured ho tabhi — warna skip).
    if new_jobs:
        try:
            sent, failed_digest, skipped = subscribers.send_digest(cfg, new_jobs)
            if skipped:
                print(f"Email digest skip: {skipped}")
            else:
                print(f"Email digest: {sent} subscribers ko bheja"
                      + (f", {failed_digest} fail" if failed_digest else ""))
        except Exception as e:  # noqa: BLE001 - digest fail ho to run na ruke
            print(f"[EMAIL-DIGEST] fail: {e}")
    # Naye jobs par keyword alert rules (site ke Alerts tab se).
    if new_jobs:
        try:
            checked = alerts.check_jobs(cfg, new_jobs)
            if checked["matched"]:
                print(f"[ALERTS] jobs: {checked['matched']} matched,"
                      f" {checked['sent']} emailed")
        except Exception as e:  # noqa: BLE001 - alert fail ho to run na ruke
            print(f"[ALERTS] jobs fail: {e}")
    if failed:
        print(f"Failed sources: {', '.join(failed)}")
    if new_jobs:
        print("\n--- NAYI JOBS ---")
        for j in new_jobs[:10]:
            print(format_message(j))
            print("-" * 50)
    print("\nDone.\n")
    return new_jobs, notified, failed


def main():
    ap = argparse.ArgumentParser(description="BPPRA + Gov Jobs Tracker")
    ap.add_argument("--run", action="store_true", help="ek check run (default)")
    ap.add_argument("--watch", action="store_true",
                    help="auto-run loop: har schedule.interval_minutes par"
                         " (website live feed ke liye)")
    ap.add_argument("--show", action="store_true", help="recent jobs list")
    ap.add_argument("--enrich", action="store_true",
                    help="purani jobs ka detail fetch karke apply-info"
                         " (phone/email) bhare")
    ap.add_argument("--notices", action="store_true",
                    help="sirf BPPRA tender/notice URLs refresh karein"
                         " (data/bppra_notices.json)")
    ap.add_argument("--wa-login", action="store_true",
                    help="WhatsApp QR login (ek baar)")
    ap.add_argument("--test", action="store_true",
                    help="test notification bhejo")
    args = ap.parse_args()

    cfg = load_config()
    set_policy(cfg.get("retries", 3), cfg.get("retry_delay_seconds", 3))
    storage.initialize()

    if args.wa_login:
        from notify.whatsapp import login
        wa = (cfg.get("notifications") or {}).get("whatsapp") or {}
        login(wa.get("profile_dir", "wa_profile"))
        return

    if args.test:
        ncfg = cfg.get("notifications") or {}
        msg = "Test alert - BPPRA + Gov Jobs Tracker setup OK!"
        channels = delivery.enabled_channels(ncfg)
        results = []
        if "desktop" in channels:
            results.append(delivery.send_desktop("Tracker Test", msg))
        if "ntfy" in channels:
            ntfy = channels["ntfy"]
            results.append(delivery.send_ntfy(ntfy.get("server", "https://ntfy.sh"),
                                              ntfy["topic"], "Tracker Test", msg))
        print(f"Test alerts accepted: {sum(results)}/{len(results)}")
        return

    if args.show:
        rows = storage.recent_jobs(30)
        if not rows:
            print("Abhi tak koi job save nahi.")
        for r in rows:
            print(f" - {r[0]} [{r[1]}/{r[2]}] posted={r[3]} last={r[4]} "
                  f"contact={r[5] or '-'} {r[6] or ''}")
        return

    if args.notices:
        result = notices.fetch_notices()
        print(f"[NOTICES] {result['count']} posts -> data/bppra_notices.json")
        print(f"  OK: {', '.join(result['sections_ok']) or '-'}"
              f" | Failed: {', '.join(result['sections_failed']) or '-'}")
        try:
            checked = alerts.check_notices(cfg, result)
            if checked["matched"]:
                print(f"  [ALERTS] {checked['matched']} matched,"
                      f" {checked['sent']} emailed")
        except Exception as e:  # noqa: BLE001
            print(f"  [ALERTS] fail: {e}")
        for post in result["posts"][:10]:
            print(f"  - [{post['section']}] {post['title'][:70]}")
            print(f"    {post['url']}")
        return

    if args.enrich:
        cap = int(cfg.get("enrich_max_per_run", 12))
        pending = storage.jobs_missing_contact(limit=200)
        print(f"[ENRICH] {len(pending)} jobs me phone/email missing"
              f" (max {cap} is run me)...")
        done = 0
        for j in pending[:cap]:
            enrich_job(j)
            storage.update_contact(j["id"], j)
            done += 1
            info = " | ".join(x for x in [
                j.get("contact_phone"), j.get("contact_email"),
                j.get("contact_person")] if x) or "kuch nahi mila"
            print(f"  - {j['title'][:55]} -> {info}")
        print(f"[ENRICH] done: {done} jobs updated.")
        return

    # ---------- WATCH: auto-run har N minute (website live feed) ----------
    if args.watch:
        interval = int((cfg.get("schedule") or {}).get("interval_minutes") or 30)
        print(f"[WATCH] auto-run mode: har {interval} minute par"
              f" ek run. (Ctrl+C se band karein)")
        while True:
            try:
                run_once(cfg)
            except KeyboardInterrupt:
                raise
            except Exception as e:
                print(f"[WATCH] run fail: {e} — agli cycle me dobara")
            try:
                time.sleep(interval * 60)
            except KeyboardInterrupt:
                break
        print("\n[WATCH] band.")
        return

    # ---------- default: ek full check run ----------
    run_once(cfg)


if __name__ == "__main__":
    main()
