import base64
import copy
import json
import os
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from requests import Response, Session

import api_server
import filters
import main
import alerts
import storage
import subscribers
import verify
from datetime import datetime, timedelta, timezone
from notify import delivery, web_push
from scraper import gov


def _verified_token(email, config=None):
    """Email verify karke token — code email ki jagah DB se padha jata hai."""
    config = config or {"notifications": {}}
    with patch.object(verify.emailer, "configured", return_value=True), \
         patch.object(verify.emailer, "send", return_value=(True, "ok")):
        verify.request_code(config, email)
        with storage.connect() as conn:
            row = conn.execute(
                "SELECT code FROM email_verifications WHERE email=?",
                (str(email).strip().lower(),),
            ).fetchone()
    return verify.confirm(email, row[0])["token"]


class TrackerTests(unittest.TestCase):
    def setUp(self):
        temp = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(storage, "DB_PATH", Path(temp) / "jobs.db"))
        self.enterContext(patch.dict(os.environ, {
            "HIRELOOM_VAPID_KEY_FILE": str(Path(temp) / "vapid.pem"),
            "HIRELOOM_VAPID_SUBJECT": "mailto:alerts@example.com",
        }))
        storage.initialize()
        self.cfg = {
            "filters": {"date_from": "2026-11-20", "date_to": "2026-11-27",
                        "notify_on_unknown_quota": True},
            "notifications": {"desktop": False, "ntfy": {"enabled": True, "topic": "test"},
                              "max_per_run": 8},
            "enrich_max_per_run": 0,
            "notify_on_first_run": False,
        }

    def job(self, number, **changes):
        return {"source": "Test", "title": "Office Assistant",
                "url": f"https://example.com/post/{number}",
                "posted_date": "2026-11-24", **changes}

    def rows(self, query):
        with storage.connect() as conn:
            return conn.execute(query).fetchall()

    def test_quota_signals(self):
        cases = {
            "Posting in Balochistan. Punjab domicile only.": "blocked",
            "Balochistan Public Procurement Regulatory Authority": "unknown",
            "Balochistan quota (1), Punjab quota (3)": "eligible",
            "Open Merit (All Pakistan)": "eligible",
            "Punjab quota (1), Open Merit (2)": "unknown",
            "Quota = Sindh": "blocked",
            "Balochistan quota, Punjab domicile only": "unknown",
            "Balochistan quota: 0, Punjab quota: 1": "blocked",
            "No Balochistan quota mentioned": "unknown",
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(expected, filters.quota_status(text))
        self.assertEqual("Other", filters.match_category("Commission", {"IT": ["mis"]}))

    def test_baseline_then_distinct_titles_and_repeat(self):
        with patch.object(delivery, "send_ntfy", return_value=True) as send:
            self.assertEqual(0, main.process(self.cfg, [self.job(0)])[1])
            send.assert_not_called()
            new, sent = main.process(self.cfg, [self.job(1), self.job(1), self.job(2)])
            self.assertEqual((2, 2), (len(new), sent))
            self.assertEqual(2, send.call_count)
            self.assertIn("Verify quota", send.call_args.args[3])
            self.assertEqual(([], 0), main.process(self.cfg, [self.job(1), self.job(2)]))
            self.assertEqual(2, send.call_count)

    def test_eligibility_refresh_and_known_identifier_link_update(self):
        settings = {**self.cfg, "notify_on_first_run": True}
        ad = self.job(1, source="PPSC", title="PPSC Example (1A2026)",
                      extra={"vacancy_number": "1A2026"})
        with patch.object(delivery, "send_ntfy", return_value=True) as send:
            new, count = main.process(settings, [ad])
            self.assertEqual(1, count)
            revised = {**ad, "url": "https://example.com/improved.pdf"}
            self.assertEqual(([], 0), main.process(settings, [revised]))
            [item] = api_server.get_jobs()
            self.assertEqual(new[0]["id"], item["id"])
            self.assertEqual(revised["url"], item["url"])
            self.assertEqual(([], 0), main.process(settings, [
                {**revised, "summary": "Punjab domicile only"},
            ]))
            self.assertEqual([], api_server.get_jobs())
            send.assert_called_once()

    def test_summary_retry_only_failed_destination(self):
        cfg = copy.deepcopy(self.cfg)
        cfg["notifications"]["desktop"] = True
        cfg["notify_on_first_run"] = True
        with patch.object(delivery, "send_desktop", return_value=True) as desktop, \
             patch.object(delivery, "send_ntfy", side_effect=[False, True]) as ntfy, \
             patch.object(delivery.time, "time", return_value=1000) as now:
            new, sent = main.process(cfg, [self.job(i) for i in range(9)])
            self.assertEqual((9, 1), (len(new), sent))
            desktop.assert_called_once()
            self.assertIn("9 jobs: Verify quota", desktop.call_args.args[1])
            self.assertEqual([("ntfy", 1)], self.rows("SELECT channel, attempts FROM alert_outbox"))
            now.return_value = 1059
            self.assertEqual(([], 0), main.process(cfg, []))
            now.return_value = 1060
            self.assertEqual(([], 1), main.process(cfg, []))
            self.assertEqual(1, desktop.call_count)
            self.assertEqual(2, ntfy.call_count)
            self.assertEqual([], self.rows("SELECT id FROM alert_outbox"))

    def test_no_success_is_not_reported_as_delivered(self):
        cfg = {**self.cfg, "notify_on_first_run": True}
        with patch.object(delivery, "send_ntfy", return_value=False):
            new, sent = main.process(cfg, [self.job(1)])
        self.assertEqual((1, 0), (len(new), sent))
        self.assertEqual([(0,)], self.rows("SELECT notified FROM jobs"))

    def test_inbox_keeps_real_alerts_without_push_and_pages_visible_jobs(self):
        cfg = {**self.cfg, "notifications": {"desktop": False}}
        main.process(cfg, [self.job(0)])
        self.assertEqual([], api_server.get_notifications()["alerts"])
        first, _ = main.process(cfg, [self.job(1), self.job(2)])
        batch = [self.job(i) for i in range(3, 12)]
        main.process(cfg, batch)
        main.process(cfg, batch)
        latest = api_server.get_notifications(limit=1)
        [summary] = latest["alerts"]
        self.assertEqual((3, summary["id"]), (latest["unread_count"], latest["latest_unread_id"]))
        self.assertEqual(9, len(summary["jobs"]))
        self.assertIn("9 jobs: Verify quota", summary["body"])
        older = api_server.get_notifications(before=latest["next_before"])
        self.assertEqual(2, len(older["alerts"]))
        self.assertIsNone(older["next_before"])
        with storage.connect() as conn:
            conn.execute("UPDATE jobs SET visible=0 WHERE id=?", (first[0]["id"],))
        self.assertEqual(2, api_server.get_notifications(limit=1)["unread_count"])
        while_paging = api_server.get_notifications(before=summary["id"], read_through=older["alerts"][0]["id"])
        self.assertEqual((1, summary["id"]), (while_paging["unread_count"], while_paging["latest_unread_id"]))
        self.assertEqual(0, api_server.get_notifications(read_through=summary["id"])["unread_count"])
        remaining = api_server.get_notifications()["alerts"]
        self.assertEqual(2, len(remaining))
        self.assertEqual(first[1]["url"], remaining[1]["jobs"][0]["url"])
        with self.assertRaises(ValueError):
            api_server.get_notifications(before=-1)

    def test_kppsc_keeps_pdf_quota_tied_to_ad(self):
        html = """
        <a href="/adarchive/ad8-2026.pdf">ADVERTISEMENT NO. 8/2026</a>
        <a href="/adarchive/ad7-2026.pdf">ADVERTISEMENT NO. 7/2026</a>
        <div>ADVERTISEMENT NO. 7/2026 Last Date &amp; Time: 27-11-2026</div>
        <div>ADVERTISEMENT NO. 8/2026 Last Date &amp; Time: 28-11-2026</div>
        """
        def pdf(url, **kwargs):
            return "All Pakistan" if "ad7-" in url else "KPK domicile only"

        with patch.object(gov, "fetch_text", return_value=html), patch.object(gov, "pdf_text", pdf):
            ads = gov.fetch_kppsc()
        quota = {ad["title"]: filters.quota_status(ad["extra"]["quota_blob"]) for ad in ads}
        self.assertEqual({"KPPSC Advertisement 7/2026": "eligible",
                          "KPPSC Advertisement 8/2026": "blocked"}, quota)

    def test_ppsc_does_not_read_next_cases_quota(self):
        text = "06-RK/2026 Example post. DOMICILE: All Punjab Basis. 07-K/2026 Balochistan quota."
        self.assertEqual("blocked", filters.quota_status(gov._ppsc_quota_row(text, "6K2026")))
        self.assertEqual("eligible", filters.quota_status(gov._ppsc_quota_row(text, "7K2026")))
        html = '<a href="Adds/Advt No-13-2026 22-11-2026.pdf">PDF</a>'
        self.assertIn("13/2026", gov._ppsc_ad_map(html))

    def subscription_payload(self):
        def encode(value):
            return base64.urlsafe_b64encode(value).decode("ascii").rstrip("=")

        point = ec.generate_private_key(ec.SECP256R1()).public_key().public_bytes(
            serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
        return {"subscription": {
            "endpoint": "https://fcm.googleapis.com/fcm/send/test-subscription",
            "keys": {"p256dh": encode(point), "auth": encode(b"x" * 16)},
        }}

    def test_public_web_push_subscription_and_encrypted_delivery(self):
        web_push.init_key()
        sub = self.subscription_payload()
        server = ThreadingHTTPServer(("127.0.0.1", 0), api_server.Handler)
        self.addCleanup(server.server_close)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.shutdown)
        address = f"http://127.0.0.1:{server.server_port}"

        def send_request(route, body=None, origin=None):
            headers = {"Origin": origin or address}
            if body:
                headers["Content-Type"] = "application/json"
            request = Request(address + "/api" + route,
                              data=json.dumps(body).encode() if body else None, headers=headers)
            with urlopen(request, timeout=3) as response:
                return json.load(response)

        self.assertTrue(send_request("/push/config")["publicKey"])
        with self.assertRaises(HTTPError) as refused:
            send_request("/push/subscribe", sub, "https://other.example.com")
        self.assertEqual(403, refused.exception.code)
        refused.exception.close()
        send_request("/push/subscribe", sub)
        send_request("/push/subscribe", sub)
        self.assertEqual([(1,)], self.rows("SELECT COUNT(*) FROM push_subscriptions"))

        cfg = {**self.cfg, "notify_on_first_run": True,
               "notifications": {"desktop": False, "web_push": {"enabled": True}}}
        response = Response()
        response.status_code = 201
        with patch.object(Session, "post", return_value=response) as provider:
            new, sent = main.process(cfg, [self.job(i) for i in range(9)])
        provider.assert_called_once()
        self.assertEqual((9, 1), (len(new), sent))
        options = provider.call_args.kwargs
        self.assertFalse(options["allow_redirects"])
        self.assertEqual("aes128gcm", options["headers"]["content-encoding"])
        self.assertIn("vapid t=", options["headers"]["authorization"])
        self.assertNotIn(b"Verify quota", options["data"])
        send_request("/push/unsubscribe", sub)
        self.assertEqual([], self.rows("SELECT id FROM push_subscriptions"))

    def test_legacy_jobs_table_migration(self):
        with tempfile.TemporaryDirectory() as directory, \
             patch.object(storage, "DB_PATH", Path(directory) / "legacy.db"):
            with storage.connect() as conn:
                conn.executescript(storage.SCHEMA.replace(
                    "    contact_email TEXT,\n", ""
                ).replace(",\n    visible INTEGER NOT NULL DEFAULT 1", ""))
                conn.execute("INSERT INTO jobs (id, title) VALUES ('old', 'Legacy job')")
            storage.initialize()
            [item] = api_server.get_jobs()
            self.assertEqual("Legacy job", item["title"])
            self.assertIsNone(item["contact_email"])


class AlertTests(unittest.TestCase):
    def setUp(self):
        temp = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(storage, "DB_PATH", Path(temp) / "jobs.db"))
        storage.initialize()
        self.cfg = {"notifications": {"email": {
            "enabled": True, "username": "", "password": ""}}}
        self._tokens = {}

    def _token(self, email="alerts@example.com"):
        """Verified email ka token (dobara verify nahi karna padta)."""
        cached = self._tokens.get(email)
        if cached and verify.is_verified(email, cached):
            return cached
        token = _verified_token(email, self.cfg)
        self._tokens[email] = token
        return token

    def _rule(self, payload, email="alerts@example.com"):
        """Email verified karke rule create (verification zaroori hai)."""
        return alerts.create({**payload, "email": email,
                              "email_token": self._token(email)})

    def test_create_validate_and_separate_kinds(self):
        for payload in ({"kind": "other", "keywords": "x"},
                        {"kind": "job", "keywords": "  ", "filter": ""},
                        {"kind": "notice", "keywords": "ab" * 200},
                        # bina email/verify ke rule nahi banta
                        {"kind": "job", "keywords": "x"},
                        {"kind": "job", "keywords": "x",
                         "email": "someone@example.com"}):
            with self.subTest(payload=payload):
                with self.assertRaises(ValueError):
                    alerts.create(payload)
        job_rule = self._rule({"kind": "job", "keywords": "software, developer"})
        notice_rule = self._rule(
            {"kind": "notice", "keywords": "solar", "filter": "Tenders"})
        self.assertEqual([job_rule["id"]],
                         [r["id"] for r in alerts.list_rules("job")])
        self.assertEqual([notice_rule["id"]],
                         [r["id"] for r in alerts.list_rules("notice")])
        with self.assertRaises(ValueError):
            alerts.list_rules("other")

    def test_match_keywords_or_filter(self):
        rule = {"kind": "job", "keywords": "software engineer, developer",
                "filter": ""}
        self.assertTrue(alerts.matches(
            {"title": "Software Engineer (BS-17)", "category": "IT & Computer",
             "source": "FPSC"}, rule))
        self.assertFalse(alerts.matches({"title": "Medical Officer"}, rule))
        notice_rule = {"kind": "notice", "keywords": "", "filter": "Tenders"}
        self.assertTrue(alerts.matches(
            {"title": "x", "section": "Tenders"}, notice_rule))
        self.assertFalse(alerts.matches(
            {"title": "x", "section": "EOI"}, notice_rule))

    def test_rule_email_override(self):
        rule = self._rule({"kind": "job", "keywords": "engineer"},
                          email=" Friend@Example.COM ")
        self.assertEqual("friend@example.com", rule["email"])
        with self.assertRaises(ValueError):
            alerts.create({"kind": "job", "keywords": "x", "email": "nope",
                           "email_token": "whatever"})
        job = {"title": "Engineer", "url": "https://x/e",
               "first_seen": datetime.now(timezone.utc)
               .isoformat(timespec="seconds")}
        with patch.object(alerts.emailer, "configured", return_value=True), \
             patch.object(alerts.emailer, "send",
                          return_value=(True, "ok")) as send:
            alerts.check_jobs(self.cfg, [job])
        # Rule ki apni email hi recipient bani
        self.assertEqual("friend@example.com", send.call_args.kwargs["to"])

    def test_check_jobs_sends_once_and_logs(self):
        rule = self._rule({"kind": "job", "keywords": "engineer"})
        job = {"title": "Civil Engineer", "source": "PPSC",
               "category": "Engineering", "url": "https://x/1",
               "first_seen": datetime.now(timezone.utc)
               .isoformat(timespec="seconds")}
        with patch.object(alerts.emailer, "configured", return_value=True), \
             patch.object(alerts.emailer, "send",
                          return_value=(True, "email sent")) as send:
            first = alerts.check_jobs(self.cfg, [job])
            second = alerts.check_jobs(self.cfg, [job])
        self.assertEqual({"sent": 1, "matched": 1}, first)
        self.assertEqual({"sent": 0, "matched": 0}, second)  # dobara nahi
        self.assertEqual(1, send.call_count)
        log = alerts.recent_log("job")
        self.assertEqual("sent", log[0]["status"])
        self.assertEqual(rule["id"], log[0]["rule_id"])
        self.assertEqual(1, alerts.list_rules("job")[0]["matches"])

    def test_check_jobs_skips_old_items_and_smtp_off(self):
        self._rule({"kind": "job", "keywords": "engineer"})
        old = {"title": "Old Engineer", "url": "https://x/old",
               "first_seen": "2020-01-01T00:00:00+00:00"}
        with patch.object(alerts.emailer, "configured", return_value=False):
            result = alerts.check_jobs(self.cfg, [old])
        self.assertEqual({"sent": 0, "matched": 0}, result)  # rule se pehle ka
        fresh = {"title": "New Engineer", "url": "https://x/new",
                 "first_seen": datetime.now(timezone.utc)
                 .isoformat(timespec="seconds")}
        with patch.object(alerts.emailer, "configured", return_value=False):
            result = alerts.check_jobs(self.cfg, [fresh])
        self.assertEqual(1, result["matched"])
        self.assertEqual("skipped", alerts.recent_log("job")[0]["status"])

    def test_check_notices_only_fresh_posts(self):
        self._rule({"kind": "notice", "keywords": "solar"})
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        payload = {"generated_at": now, "posts": [
            {"title": "Solar panels tender", "section": "Tenders",
             "url": "https://n/1", "first_seen": now},
            {"title": "Old solar tender", "section": "Tenders",
             "url": "https://n/2", "first_seen": "2020-01-01T00:00:00+00:00"},
            {"title": "Water supply tender", "section": "Tenders",
             "url": "https://n/3", "first_seen": now},
        ]}
        with patch.object(alerts.emailer, "configured", return_value=True), \
             patch.object(alerts.emailer, "send",
                          return_value=(True, "ok")) as send:
            result = alerts.check_notices(self.cfg, payload)
        self.assertEqual({"sent": 1, "matched": 1}, result)
        self.assertEqual(1, send.call_count)
        self.assertIn("https://n/1", send.call_args.args[2])

    def test_api_endpoints_roundtrip(self):
        with patch.object(api_server, "load_config", return_value={}), \
             patch.object(api_server.emailer, "configured",
                          return_value=False):
            created = api_server.alerts.create(
                {"kind": "job", "keywords": "developer",
                 "email": "alerts@example.com",
                 "email_token": self._token("alerts@example.com")})
            listing = api_server.get_alerts("job")
        self.assertEqual(1, listing["count"])
        self.assertEqual(created["id"], listing["rules"][0]["id"])
        self.assertFalse(listing["email_configured"])
        self.assertTrue(alerts.delete(created["id"]))
        self.assertFalse(alerts.delete(created["id"]))


class VerifyTests(unittest.TestCase):
    """1-minute verification code — rules/subscription ka gate."""

    def setUp(self):
        temp = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(storage, "DB_PATH", Path(temp) / "jobs.db"))
        storage.initialize()
        self.cfg = {"notifications": {"email": {
            "enabled": True, "username": "me@gmail.com", "password": "x"}}}
        self.enterContext(patch.object(verify.emailer, "configured",
                                       return_value=True))
        self.enterContext(patch.object(verify.emailer, "send",
                                       return_value=(True, "ok")))

    def _request(self, email="ali@example.com"):
        result = verify.request_code(self.cfg, email)
        with storage.connect() as conn:
            row = conn.execute(
                "SELECT code, expires_at FROM email_verifications"
                " WHERE email=?",
                (email.lower(),),
            ).fetchone()
        return result, row

    def test_request_and_confirm(self):
        result, row = self._request()
        self.assertTrue(result["ok"])
        self.assertEqual(60, result["expires_in"])  # sirf 1 minute
        self.assertTrue(row[0].isdigit() and len(row[0]) == 6)
        with self.assertRaises(ValueError):
            verify.confirm("ali@example.com", "000000")  # galat code
        out = verify.confirm("ali@example.com", row[0])
        self.assertTrue(out["ok"])
        self.assertTrue(verify.is_verified("ali@example.com", out["token"]))
        self.assertFalse(verify.is_verified("ali@example.com", "wrong-token"))
        self.assertFalse(verify.is_verified("other@example.com", out["token"]))

    def test_code_expires_after_one_minute(self):
        _result, row = self._request()
        with storage.connect() as conn:
            conn.execute(
                "UPDATE email_verifications SET expires_at=?"
                " WHERE email='ali@example.com'",
                ((datetime.now(timezone.utc) - timedelta(seconds=1))
                 .isoformat(timespec="seconds"),),
            )
        with self.assertRaises(ValueError):
            verify.confirm("ali@example.com", row[0])

    def test_cooldown_and_attempt_limit(self):
        result1, row1 = self._request()
        # 60s cooldown ke andar dobara send nahi (email bombing rok)
        result2, row2 = self._request()
        self.assertFalse(result2["resent"])
        self.assertEqual(row1[0], row2[0])  # purana code hi valid hai
        self.assertEqual(60, result1["expires_in"])
        # 5 galti attempts ke baad code band
        for _ in range(5):
            with self.assertRaises(ValueError):
                verify.confirm("ali@example.com", "999999")
        with self.assertRaises(ValueError):
            verify.confirm("ali@example.com", row1[0])

    def test_require_and_forget(self):
        with self.assertRaises(ValueError):
            verify.require("ali@example.com", None)  # bina verify
        with self.assertRaises(ValueError):
            verify.require("not-an-email", "token")
        token = _verified_token("ali@example.com", self.cfg)
        verify.require(" Ali@Example.com ", token)  # case-insensitive
        self.assertTrue(verify.forget("ali@example.com"))
        with self.assertRaises(ValueError):
            verify.require("ali@example.com", token)  # forget ke baad

    def test_invalid_email_rejected(self):
        with self.assertRaises(ValueError):
            verify.request_code(self.cfg, "nope")
        with self.assertRaises(ValueError):
            verify.confirm("nope", "123456")


class SubscriberTests(unittest.TestCase):
    def setUp(self):
        temp = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(storage, "DB_PATH", Path(temp) / "jobs.db"))
        storage.initialize()
        self.cfg = {"notifications": {"email": {
            "enabled": True, "username": "me@gmail.com", "password": "x"}}}
        # Local .env se SMTP configured ho sakta hai — tests real email na bhejen.
        self.enterContext(patch.object(subscribers.emailer, "configured",
                                       return_value=False))
        self._tokens = {}

    def _token(self, email):
        """Verified email ka token — subscribe ke liye zaroori."""
        cached = self._tokens.get(email)
        if cached and verify.is_verified(email, cached):
            return cached
        token = _verified_token(email, self.cfg)
        self._tokens[email] = token
        return token

    def test_subscribe_validates_normalizes_and_dedupes(self):
        with self.assertRaises(ValueError):
            subscribers.subscribe({"email": "not-an-email"}, self.cfg)
        # Bina verification code ke subscription nahi hota
        with self.assertRaises(ValueError):
            subscribers.subscribe({"email": "friend@example.com"}, self.cfg)
        first = subscribers.subscribe(
            {"email": "  Friend@Example.COM ", "source": "footer",
             "email_token": self._token("friend@example.com")}, self.cfg)
        self.assertTrue(first["ok"])
        self.assertEqual("friend@example.com", first["subscriber"]["email"])
        self.assertFalse(first["welcome_sent"])  # SMTP configured nahi
        again = subscribers.subscribe(
            {"email": "friend@example.com",
             "email_token": self._token("friend@example.com")}, self.cfg)
        self.assertEqual(first["subscriber"]["id"], again["subscriber"]["id"])
        self.assertEqual(1, len(subscribers.list_subscribers()))

    def test_unsubscribe_and_reactivate(self):
        email = "a@b.com"
        token = self._token(email)
        subscribers.subscribe({"email": email,
                               "email_token": token}, self.cfg)
        self.assertTrue(subscribers.unsubscribe({"email": "A@B.com"}))
        # Unsubscribe ne email poori DB se hata di (verification record bhi)
        self.assertFalse(verify.is_verified(email, token))
        self.assertFalse(subscribers.unsubscribe({"email": "a@b.com"}))
        self.assertEqual([], subscribers.active_emails())
        # Wapas aana ho to dobara code verify karna parta hai
        subscribers.subscribe({"email": email,
                               "email_token": self._token(email)}, self.cfg)
        self.assertEqual([email], subscribers.active_emails())

    def test_digest_sends_only_to_active_and_caps_jobs(self):
        subscribers.subscribe({"email": "one@x.com",
                               "email_token": self._token("one@x.com")}, self.cfg)
        subscribers.subscribe({"email": "two@x.com",
                               "email_token": self._token("two@x.com")}, self.cfg)
        subscribers.unsubscribe({"email": "two@x.com"})
        jobs = [{"title": f"Job {i}", "source": "FPSC"} for i in range(15)]
        with patch.object(subscribers.emailer, "configured", return_value=True), \
             patch.object(subscribers.emailer, "send", return_value=(True, "ok")) as send:
            sent, failed, skipped = subscribers.send_digest(self.cfg, jobs)
        self.assertEqual((1, 0, None), (sent, failed, skipped))
        self.assertEqual(1, send.call_count)
        self.assertEqual("one@x.com", send.call_args.kwargs["to"])
        body = send.call_args.args[2]
        self.assertIn("New jobs found: 15", body)
        self.assertIn("Job 0", body)
        self.assertNotIn("Job 10", body)  # digest cap = 10

    def test_digest_skips_without_smtp_or_jobs(self):
        self.assertEqual((0, 0, "no new jobs"),
                         subscribers.send_digest(self.cfg, []))
        subscribers.subscribe({"email": "a@b.com",
                               "email_token": self._token("a@b.com")},
                              self.cfg)
        with patch.object(subscribers.emailer, "configured", return_value=False):
            reason = subscribers.send_digest(self.cfg, [{"title": "x"}])[2]
        self.assertIn("SMTP", reason)

    def test_api_subscribe_roundtrip(self):
        result = api_server.subscribers.subscribe(
            {"email": "api@x.com", "source": "footer",
             "email_token": self._token("api@x.com")}, self.cfg)
        self.assertTrue(result["ok"])
        listing = api_server.subscribers.list_subscribers()
        self.assertEqual(1, len(listing))
        self.assertEqual("active", listing[0]["status"])
        self.assertTrue(api_server.subscribers.unsubscribe({"email": "api@x.com"}))
        # Unsubscribe ke baad email + verification dono gayab
        self.assertEqual(0, len(api_server.subscribers.list_subscribers()))


if __name__ == "__main__":
    unittest.main()
