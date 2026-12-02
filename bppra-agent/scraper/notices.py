#!/usr/bin/env python3
"""Scrape BPPRA tender/notice post URLs from the prerendered listing pages.

Covers only the four notice sections selected by the user:
  Tenders, EOI, RFP, PreQualification

Output is a JSON file (data/bppra_notices.json) consumed by api_server.py.
No job rows are written to SQLite by this module.
"""
import hashlib
import json
import os
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
from urllib3.exceptions import InsecureRequestWarning

try:
    import warnings
    warnings.filterwarnings("ignore", category=InsecureRequestWarning)
except Exception:
    pass

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
OUT_FILE = DATA_DIR / "bppra_notices.json"

BASE_URL = "https://bpptwo.vdc.services:5451"
SECTIONS = (
    ("Tenders", "/Tenders"),
    ("EOI", "/EOI"),
    ("RFP", "/RFP"),
    ("PreQualification", "/PreQualification"),
)
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; HireLoomNotices/1.0)"}
TIMEOUT = 25
TRIES = 3


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _clean(text):
    return re.sub(r"\s+", " ", text or "").strip()


def _normalize_url(href):
    href = (href or "").replace("&amp;", "&").strip()
    # Source has at least one malformed RFP URL: ?id=1170Nitflaf=true
    href = re.sub(r"(id=\d+)(Nitflaf=true)", r"\1&\2", href)
    # Source also emits https://host//Reports/... in a few rows.
    href = re.sub(r"^(https?://[^/]+)//+", r"\1/", href)
    return href


def _get(url):
    last = None
    for attempt in range(TRIES):
        try:
            response = requests.get(url, headers=HEADERS, timeout=TIMEOUT, verify=False)
            response.raise_for_status()
            return response.text
        except Exception as error:  # noqa: BLE001 - retry every network/parse failure
            last = error
            if attempt < TRIES - 1:
                time.sleep(1 + attempt)
    raise RuntimeError(f"{url} failed after {TRIES} tries: {last}")


def _existing():
    try:
        with open(OUT_FILE, encoding="utf-8") as handle:
            data = json.load(handle)
        first_seen = {p["id"]: p.get("first_seen") for p in data.get("posts", []) if p.get("id")}
        by_section = {}
        for post in data.get("posts", []):
            by_section.setdefault(post.get("section"), []).append(post)
        return first_seen, by_section, data
    except (OSError, ValueError, TypeError, KeyError):
        return {}, {}, {"posts": []}


def _save(payload):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    temp = OUT_FILE.with_suffix(".tmp")
    with open(temp, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)
    os.replace(temp, OUT_FILE)


def _department(row):
    text = _clean(row.get_text(" ", strip=True)) if row else ""
    match = re.search(r"Department:\s*(.*?)\s*District:", text)
    if match:
        return match.group(1).strip(" .|")
    match = re.search(r"Department:\s*(.+)$", text)
    return match.group(1).strip(" .|") if match else ""


def _title_from_box(box):
    node = box.select_one(".td-title-link") if box else None
    if node:
        return node, _clean(node.get_text(" ", strip=True))
    top = box.select_one(".td-title-top") if box else None
    if not top:
        return None, ""
    clone = BeautifulSoup(str(top), "html.parser")
    for junk in clone.select(".td-title-flags"):
        junk.decompose()
    return top, _clean(clone.get_text(" ", strip=True))


def _parse_section(section, path):
    soup = BeautifulSoup(_get(BASE_URL + path), "html.parser")
    grouped = {}
    for anchor in soup.select("a.td-doc-link"):
        box = (anchor.find_parent(class_=lambda c: c and "td-title-docs" in c)
               or anchor.find_parent("tr"))
        title_node, title = _title_from_box(box)
        if not title:
            continue

        href = _normalize_url(anchor.get("href", ""))
        if href and not href.startswith(("http://", "https://")):
            href = urljoin(BASE_URL + path, href)
        if not href:
            continue

        doc_type = _clean(anchor.get("title") or anchor.get_text(" ", strip=True)) or "Document"
        ref = ""
        if title_node:
            bold = title_node.find("b")
            if bold:
                ref = _clean(bold.get_text(" ", strip=True))

        row = box.find_parent("tr") if box else None
        key = (title, ref)
        post = grouped.setdefault(key, {
            "section": section,
            "title": title,
            "ref_no": ref,
            "department": _department(row),
            "links": [],
        })
        if not any(link["url"] == href for link in post["links"]):
            post["links"].append({"type": doc_type, "url": href})
    return list(grouped.values())


def fetch_notices():
    """Refresh the notice JSON. Returns the full payload/summary dict."""
    previous, cached_by_section, cached = _existing()
    generated_at = now_iso()
    posts, ok, failed = [], [], []

    for section, path in SECTIONS:
        try:
            found = _parse_section(section, path)
            if not found:
                raise RuntimeError("no post links found")
            posts.extend(found)
            ok.append(section)
        except Exception as error:  # noqa: BLE001
            failed.append(section)
            print(f"  [FAIL] BPPRA notices {section}: {error}")
            # Keep the last good snapshot for an unavailable section.
            posts.extend(cached_by_section.get(section, []))

    # Never wipe a good cache because of a temporary total outage.
    if not posts:
        if cached.get("posts"):
            print("  [WARN] All notice pages failed - keeping cached list.")
            cached["generated_at"] = generated_at
            cached["sections_ok"] = []
            cached["sections_failed"] = failed
            cached["cached"] = True
            return cached
        posts = cached.get("posts", [])

    for post in posts:
        identifier = hashlib.sha1(
            (post["section"] + "|" + post["title"] + "|" + post.get("ref_no", ""))
            .encode("utf-8")
        ).hexdigest()[:12]
        post["id"] = identifier
        post["first_seen"] = previous.get(identifier) or generated_at
        post["scraped_at"] = generated_at
        post["types"] = [link["type"] for link in post.get("links", [])]
        post["url"] = post["links"][0]["url"] if post.get("links") else ""

    posts.sort(key=lambda p: (p["section"], p["title"]))
    payload = {
        "generated_at": generated_at,
        "count": len(posts),
        "sections_ok": ok,
        "sections_failed": failed,
        "cached": bool(failed),
        "posts": posts,
    }
    _save(payload)
    return payload


def load_notices():
    """Read the cache for the API; never raises on a missing file."""
    try:
        with open(OUT_FILE, encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return {"generated_at": None, "count": 0, "posts": [],
                "sections_ok": [], "sections_failed": [], "cached": False}


if __name__ == "__main__":
    result = fetch_notices()
    print(f"Notices: {result['count']} posts | OK: {', '.join(result['sections_ok']) or '-'}"
          f" | Failed: {', '.join(result['sections_failed']) or '-'}")
    print("Saved ->", OUT_FILE)
