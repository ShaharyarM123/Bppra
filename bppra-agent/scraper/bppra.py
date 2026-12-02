"""
BPPRA sources: official site + backups (jobscenter, Google News RSS,
DuckDuckGo web search). Har function @retry se uniform 3 tries karega.
"""
import re
import ssl
import json
import urllib.parse
import urllib.request

from .retry import retry
from .models import Job
from .extractor import extract_contact

CTX = ssl._create_unverified_context()  # kuch govt sites ka cert expire hota hai
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
      "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36")


def fetch(url: str, timeout: int = 30) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, context=CTX, timeout=timeout) as r:
        return r.read().decode("utf-8", "ignore")


def _strip(html: str) -> str:
    html = re.sub(r"<script[\s\S]*?</script>", " ", html, flags=re.I)
    html = re.sub(r"<style[\s\S]*?</style>", " ", html, flags=re.I)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()


# ---------------- 1. Official BPPRA site ----------------

@retry
def fetch_bppra_official() -> list:
    """bppra.gob.pk - Blazor site, abhi partially down.
    3 retries ke baad fail -> caller backup use karega."""
    jobs = []
    base = "https://bppra.gob.pk"
    for path in ("/", "/Tenders"):
        html = fetch(base + path, timeout=25)
        if not html or len(html) < 500:
            raise RuntimeError(f"BPPRA {path} empty/500")
        # tender/job cards jo page par visible ho
        for m in re.finditer(
                r'<a[^>]+href="([^"]*(?:tender|job|Tender|Job)[^"]*)"[^>]*>'
                r'([\s\S]{10,300}?)</a>', html):
            title = _strip(m.group(2))[:160]
            if len(title) < 8:
                continue
            url = urllib.parse.urljoin(base, m.group(1))
            contact = extract_contact(title)
            jobs.append(Job(
                title=title, url=url, source="BPPRA Official",
                summary=title, **contact).to_dict())
    if not jobs:
        # site up hai par abhi koi listing render nahi hui
        raise RuntimeError("BPPRA official: koi listing nahi mili")
    return jobs


# ---------------- 2. jobscenter.pk (verified working) ----------------

@retry
def fetch_jobscenter() -> list:
    html = fetch("https://jobscenter.pk/bppra-jobs/", timeout=30)
    if "BPPRA" not in html.upper():
        raise RuntimeError("jobscenter: BPPRA content nahi mila")

    posted = re.search(r"Posted Date:\s*</b>\s*([A-Z][a-z]+ \d{1,2}, \d{4})", html)
    last = re.search(r"Last Date:\s*([A-Z][a-z]+ \d{1,2}, \d{4})", html)
    # vacant positions list
    vac_sec = re.search(r"Vacant Positions([\s\S]{0,4000}?)(?:Detail of|How to Apply)",
                        html, re.I)
    positions = []
    if vac_sec:
        positions = [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", li)).strip()
                     for li in re.findall(r"<li[^>]*>([\s\S]*?)</li>", vac_sec.group(1))]
        positions = [p for p in positions if 3 < len(p) < 90]

    text = _strip(html)
    contact = extract_contact(text)
    url = "https://jobscenter.pk/bppra-jobs/"

    out = []
    if positions:
        for p in positions:
            c = extract_contact(p + " " + text[:2000])
            out.append(Job(
                title=f"BPPRA: {p}", url=url, source="JobsCenter",
                posted_date=str(posted.group(1)) if posted else None,
                last_date=str(last.group(1)) if last else None,
                summary=p, **c).to_dict())
    else:
        title_m = re.search(r"<h1[^>]*>([\s\S]*?)</h1>", html, re.I)
        title = _strip(title_m.group(1)) if title_m else "BPPRA Jobs (latest)"
        out.append(Job(
            title=title, url=url, source="JobsCenter",
            posted_date=str(posted.group(1)) if posted else None,
            last_date=str(last.group(1)) if last else None,
            summary=text[:400], **contact).to_dict())
    return out


# ---------------- 3. Google News RSS (free API) ----------------

@retry
def fetch_google_news() -> list:
    q = urllib.parse.quote("BPPRA jobs OR tender OR vacancy")
    url = (f"https://news.google.com/rss/search?q={q}"
           f"&hl=en-PK&gl=PK&ceid=PK:en")
    xml = fetch(url, timeout=25)
    items = re.findall(
        r"<item><title>(.*?)</title>\s*<link>(.*?)</link>.*?"
        r"<pubDate>(.*?)</pubDate>", xml, re.S)
    if not items:
        raise RuntimeError("Google News: koi item nahi")
    out = []
    for title, link, pub in items[:15]:
        title = (title.replace("&amp;", "&").replace("&#39;", "'")
                 .replace("&quot;", '"').strip())
        if not re.search(r"bppra|balochistan public procurement", title, re.I):
            continue
        c = extract_contact(title)
        out.append(Job(
            title=title, url=link.strip(), source="Google News",
            posted_date=pub.strip(), summary=title, **c).to_dict())
    return out


# ---------------- 4. DuckDuckGo web search ----------------

@retry
def fetch_web_search() -> list:
    q = urllib.parse.quote_plus("BPPRA jobs site:jobz.pk OR site:pakistanjobs.pk")
    req = urllib.request.Request(
        f"https://html.duckduckgo.com/html/?q={q}",
        headers={"User-Agent": UA})
    with urllib.request.urlopen(req, context=CTX, timeout=25) as r:
        html = r.read().decode("utf-8", "ignore")
    results = re.findall(
        r'<a[^>]+class="result__a"[^>]+href="([^"]+)"[^>]*>([\s\S]*?)</a>', html)
    if not results:
        raise RuntimeError("DDG: koi result nahi")
    out = []
    for href, title in results[:10]:
        title = _strip(title)
        if "duckduckgo.com/l/" in href:  # redirect wrapper unwrap
            qs = urllib.parse.parse_qs(urllib.parse.urlparse(href).query)
            href = qs.get("uddg", [href])[0]
        if not re.search(r"bppra|balochistan public procurement", title, re.I):
            continue
        c = extract_contact(title)
        out.append(Job(title=title, url=href, source="WebSearch",
                       summary=title, **c).to_dict())
    return out
