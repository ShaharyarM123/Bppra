"""
Government job websites:
  - FPSC  : free JSON API (federal) - "[Balochistan Quota]" direct
  - NJP   : National Job Portal per-job API - "Quota= Balochistan"
  - PPSC  : Punjab ads - main ad PDF se domicile/quota check
            (Punjab seats jo Balochistan walon ke liye open hon)
  - BPSC  : Balochistan PSC - hamesha eligible
  - KPPSC : KPK ads - sirf All Pakistan/Balochistan quota wale
Har function @retry se uniform 3 tries karega.
"""
import io
import re
import ssl
import json
from functools import lru_cache
from html import unescape
import urllib.parse
import urllib.request

from bs4 import BeautifulSoup

from .retry import retry
from .models import Job
from .extractor import extract_contact

try:
    from pypdf import PdfReader
except ImportError:          # pypdf optional - quota check degrade karega
    PdfReader = None

CTX = ssl._create_unverified_context()  # fpsc.gov.pk ka cert expire hai
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
      "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36")


def fetch(url: str, timeout: int = 30) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, context=CTX, timeout=timeout) as r:
        return r.read()


def fetch_text(url: str, timeout: int = 30) -> str:
    return fetch(url, timeout).decode("utf-8", "ignore")


def pdf_text(url: str, timeout: int = 60) -> str:
    """PDF download + text extraction (quota/domicile ke liye)."""
    if PdfReader is None:
        return ""
    raw = fetch(url, timeout)
    if not raw.startswith(b"%PDF"):
        return ""
    reader = PdfReader(io.BytesIO(raw))
    return "\n".join((p.extract_text() or "") for p in reader.pages)


def _strip(html: str) -> str:
    html = re.sub(r"<script[\s\S]*?</script>", " ", html, flags=re.I)
    html = re.sub(r"<style[\s\S]*?</style>", " ", html, flags=re.I)
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", html))).strip()


# ================= FPSC (federal - free JSON API) =================

@retry
def fetch_fpsc() -> list:
    raw = fetch_text("https://fpsc.gov.pk/api/jobs", timeout=25)
    data = json.loads(raw)
    items = data.get("data") or []
    if not items:
        raise RuntimeError("FPSC API: khali")

    out = []
    for it in items:
        title = (it.get("title") or "").strip()
        # Exam notices jobs nahi hain (FPO/CSS examinations skip)
        if re.search(r"examination|admission certificate|time table",
                     title, re.I) and \
           not re.search(r"vacant|posts?\s+of|recruitment|jobs?", title, re.I):
            continue
        desc_html = it.get("description") or ""
        desc_text = _strip(desc_html)
        # FPSC ads me Balochistan Quota seedhe title/desc me hota hai
        quota_blob = f"{title} {desc_text}"
        # PDF links (relative -> absolute)
        pdfs = re.findall(r'href="(/uploads/[^"]+\.pdf[^"]*)"', desc_html, re.I)
        pdf_url = ("https://fpsc.gov.pk" + pdfs[0]) if pdfs else None
        # DIRECT DETAIL PAGE: fpsc.gov.pk/jobs/{id} - specific job ka apna page
        url = f"https://fpsc.gov.pk/jobs/{it.get('id')}"
        # NJP links (in ads se per-job IDs milte hain)
        njp_ids = re.findall(r"njp\.gov\.pk/jobs/(\d+)", desc_html)
        contact = extract_contact(desc_text)
        out.append(Job(
            title=title, url=url, source="FPSC",
            posted_date=it.get("date") or it.get("expiryDate"),
            last_date=it.get("expiryDate"),
            summary=desc_text[:400],
            extra={"njp_ids": njp_ids, "quota_blob": quota_blob,
                   "pdf": pdf_url},
            **contact).to_dict())
    return out


# ================= NJP (National Job Portal) =================

@retry
def fetch_njp(job_ids: list) -> list:
    """FPSC se mili NJP IDs - har detail API se quota padhte hain."""
    if not job_ids:
        raise RuntimeError("NJP: koi job ID nahi (FPSC se aati hain)")
    out = []
    for jid in job_ids[:10]:
        raw = fetch_text(f"https://njp.gov.pk/api/jobs/{jid}", timeout=30)
        data = json.loads(raw)
        job = (data.get("data") or {}).get("job") or {}
        if not job:
            continue
        desc = job.get("description") or ""
        # desc me "Quota= Balochistan (Open Merit)" jaisa hota hai
        contact = extract_contact(desc)
        out.append(Job(
            title=job.get("title") or f"NJP job {jid}",
            url=f"https://njp.gov.pk/jobs/{jid}",
            source="NJP",
            posted_date=job.get("created_at") or job.get("date"),
            last_date=job.get("last_date") or job.get("expiry_date"),
            summary=desc[:400],
            extra={"quota_blob": f"{job.get('title','')} {desc[:800]}"},
            **contact).to_dict())
    if not out:
        raise RuntimeError("NJP: koi valid job nahi mili")
    return out


# ================= PPSC (Punjab - quota PDF check) =================

def _ppsc_ad_pdfs(home_html: str) -> list:
    return ["https://ppsc.gop.pk/" + p.replace(" ", "%20")
            for p in re.findall(r'href="((?:Adds|adds)/[^"]+\.pdf[^"]*)"', home_html)]


def _ppsc_ad_map(home_html: str) -> dict:
    """ad no ("13/2026") -> ad PDF URL mapping (link + quota dono)."""
    m = {}
    for p in _ppsc_ad_pdfs(home_html):
        nm = re.search(r"Adv(?:t|ertisement)?\s*No[.\-:]?\s*(\d+)[-/](\d{4})",
                       urllib.parse.unquote(p), re.I)
        if nm:
            m[f"{int(nm.group(1))}/{nm.group(2)}"] = p
    return m


PPSC_CASE_IN_AD = re.compile(
    r"\b(\d{1,3})\s*[-/]?\s*([A-Z]{1,3})\s*[-/]?\s*(20\d{2})\b", re.I
)


def _ppsc_quota_row(ad_text, case):
    cases = list(PPSC_CASE_IN_AD.finditer(ad_text))
    matches = {}
    for index, match in enumerate(cases):
        number, letters, year = match.groups()
        letters = letters.upper()
        identifier = f"{int(number)}{letters}{year}"
        end = cases[index + 1].start() if index + 1 < len(cases) else len(ad_text)
        row = ad_text[match.end():min(end, match.end() + 1800)]
        matches[identifier] = row
        # Printed PPSC ads can prefix the case letters with R (06-RK/2026).
        if letters.startswith("R") and len(letters) > 1:
            matches.setdefault(f"{int(number)}{letters[1:]}{year}", row)
    return matches.get(case, "")


def _ppsc_jd_map() -> dict:
    """case no ("6K2026") -> per-post Job Description PDF.
    JobDescription.aspx par 400+ JD PDFs, filename me case hota hai:
    JD6K2026_261124102049.pdf  -> seedha us POST ka detail PDF."""
    try:
        html = fetch_text("https://ppsc.gop.pk/JobDescription.aspx", timeout=30)
    except Exception:
        return {}
    m = {}
    for p in re.findall(r"""href=['"](JobDescription/[^'"]+\.pdf[^'"]*)['"]""",
                        html, re.I):
        cm = re.search(r"JD(\d{1,3}[A-Z]{1,3}\d{4})[_\-]", p, re.I)
        if cm:
            m[cm.group(1).upper()] = \
                "https://ppsc.gop.pk/" + p.replace(" ", "%20")
    return m


@retry
def fetch_ppsc() -> list:
    home = fetch_text("https://ppsc.gop.pk/", timeout=30)
    html = fetch_text("https://ppsc.gop.pk/Jobs.aspx", timeout=30)
    ad_map = _ppsc_ad_map(home)
    jd_map = _ppsc_jd_map()
    # ad PDF filename me date hoti hai ("...22-11-2026...") - date se bhi map
    ad_date_map = {}
    for p in _ppsc_ad_pdfs(home):
        dm = re.search(r"(\d{2}-\d{2}-\d{4})", p)
        if dm:
            ad_date_map.setdefault(dm.group(1), set()).add(p)
    rows = re.findall(r"<tr[^>]*>([\s\S]*?)</tr>", html, re.I)
    if not rows:
        raise RuntimeError("PPSC: koi row nahi")

    @lru_cache(maxsize=None)
    def ad_text(url):
        try:
            return pdf_text(url, timeout=30)
        except Exception:
            return ""

    out = []
    for row in rows:
        cells = [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", td)).strip()
                 for td in re.findall(r"<td[^>]*>([\s\S]*?)</td>", row, re.I)]
        cells = [c for c in cells if c]
        if len(cells) < 4:
            continue
        # Header row skip
        if any(c.upper() in ("CASE NO", "POST NAME", "SR NO", "AD NO")
               for c in cells):
            continue
        # SR | AD NO | CASE NO | POST NAME | FEE | DEPT | AD DATE | CLOSING
        # case no = format like 6K2026 / 12H2026
        case = next((c for c in cells
                     if re.fullmatch(r"\d{1,3}[A-Z]{1,3}\d{4}", c)), None)
        # post = case ke turant baad wala cell (column order guaranteed)
        post = None
        if case:
            idx = cells.index(case)
            if idx + 1 < len(cells):
                post = cells[idx + 1]
        if not post:
            post = next((c for c in cells if 4 < len(c) < 90
                         and not re.fullmatch(r"[\d/\s|-]+", c)
                         and not re.fullmatch(r"\d{1,3}[A-Z]{1,3}\d{4}", c)),
                        None)
        if not post:
            continue
        # Exam advertisements jobs nahi hain
        if re.search(r"examination|admission|screening test|written test",
                     post, re.I) and \
           not re.search(r"post|recruitment|vacanc|appointment", post, re.I):
            continue
        dates = re.findall(r"\b\d{2}-\d{2}-\d{4}\b", " | ".join(cells))
        ad_date = dates[0] if dates else None
        close_date = dates[-1] if len(dates) > 1 else None
        # dept = sabse lamba cell (post/case/date alag)
        dept = ""
        for c in cells:
            if c not in (post, case) and len(c) > len(dept) \
                    and not re.search(r"\d{2}-\d{2}-\d{4}", c) \
                    and not re.fullmatch(r"[\d/\s|-]+", c):
                dept = c

        adno = next((c for c in cells if re.fullmatch(r"\d+/\d{4}", c)), None)
        ad_url = None
        if adno:
            number, year = adno.split("/")
            ad_url = ad_map.get(f"{int(number)}/{year}")
        dated_urls = ad_date_map.get(ad_date, set())
        if not ad_url and len(dated_urls) == 1:
            ad_url = next(iter(dated_urls))

        row_pdf = re.search(
            r'href=["\x27]((?:JobDescription|Adds)/[^"\x27]+\.pdf[^"\x27]*)["\x27]',
            row, re.I,
        )
        detail_url = jd_map.get(case)
        if row_pdf:
            path = row_pdf.group(1)
            linked_pdf = urllib.parse.urljoin("https://ppsc.gop.pk/", path.replace(" ", "%20"))
            if path.lower().startswith("adds/"):
                ad_url = linked_pdf
            else:
                detail_url = linked_pdf
        url = detail_url or ad_url or "https://ppsc.gop.pk/Jobs.aspx"
        quota_blob = _ppsc_quota_row(ad_text(ad_url), case) if ad_url and case else ""
        if not quota_blob and row_pdf and detail_url:
            quota_blob = ad_text(detail_url)[:4000]

        contact = extract_contact(quota_blob)
        out.append(Job(
            title=f"PPSC: {post}" + (f" ({case})" if case else ""),
            url=url, source="PPSC",
            posted_date=ad_date, last_date=close_date,
            summary=f"{post} - {dept}"[:400],
            extra={"quota_blob": quota_blob, "dept": dept, "vacancy_number": case},
            **contact).to_dict())

    if not out:
        raise RuntimeError("PPSC: koi valid post nahi")
    return out


# ================= BPSC (Balochistan) =================

@retry
def fetch_bpsc() -> list:
    html = fetch_text("https://bpsc.gob.pk/BPSC/pages?jobs", timeout=30)
    if "job" not in html.lower():
        raise RuntimeError("BPSC: page nahi mila")
    # entries: title text + uploads/Jobs/*.pdf|jpeg links
    blocks = re.findall(
        r'<a[^>]+href="(https://bpsc\.gob\.pk/uploads/Jobs/[^"]+)"[^>]*>'
        r'([\s\S]{0,400}?)</a>', html, re.I)
    # titles page par alag anchors me hain - visible text se pair karo
    text = _strip(html)
    entries = re.findall(
        r"([A-Z][A-Za-z&/() \-]{10,120}?\((?:\d{2}-\d{2}-\d{4}|\d{1,2}[A-Za-z]{3} \d{4})\))",
        text)
    if not entries and not blocks:
        # fallback: har title line jo date rakhti ho
        entries = re.findall(
            r"((?:Advertisement|Press Release|Corrigendum|Public Notice|"
            r"Notification)[^.]{5,140}?\(\d{2}-\d{2}-\d{4}\))", text)
    if not entries and not blocks:
        raise RuntimeError("BPSC: koi entry nahi mili")

    out = []
    urls = [b[0] for b in blocks]
    for i, title in enumerate(entries[:15]):
        title = title.strip()
        m = re.search(r"\((\d{2}-\d{2}-\d{4})\)", title)
        url = urls[i] if i < len(urls) else "https://bpsc.gob.pk/BPSC/pages?jobs"
        contact = extract_contact(title)
        out.append(Job(
            title=f"BPSC: {title}", url=url, source="BPSC",
            posted_date=m.group(1) if m else None,
            summary=title,
            **contact).to_dict())
    return out


# ================= KPPSC =================

KPPSC_AD_NUMBER = re.compile(r"\bADVERTISEMENT\s+NO\.?\s*(\d+/\d{4})\b", re.I)


def _kppsc_pdfs(html, base):
    links = {}
    for anchor in BeautifulSoup(html, "html.parser").find_all("a", href=True):
        url = urllib.parse.urljoin(base, anchor["href"])
        parts = urllib.parse.urlsplit(url)
        if parts.hostname not in ("kppsc.gov.pk", "www.kppsc.gov.pk"):
            continue
        if not parts.path.lower().endswith(".pdf"):
            continue
        match = KPPSC_AD_NUMBER.search(anchor.get_text(" ", strip=True))
        if match:
            number, year = match[1].split("/")
        else:
            filename = urllib.parse.unquote(parts.path.rsplit("/", 1)[-1])
            match = re.search(r"(?<!\d)(\d{1,2})[-_ ]+(20\d{2})(?!\d)", filename)
            if not match:
                continue
            number, year = match.groups()
        links.setdefault(f"{int(number)}/{year}", set()).add(url)
    return links


@retry
def fetch_kppsc() -> list:
    base = "https://kppsc.gov.pk/"
    html = fetch_text(base, timeout=30)
    text = _strip(html)
    ads = list(KPPSC_AD_NUMBER.finditer(text))
    ad_rows = []
    for index, match in enumerate(ads):
        end = ads[index + 1].start() if index + 1 < len(ads) else len(text)
        details = text[match.end():min(end, match.end() + 200)]
        closing = re.search(r"Last Date\s*&?\s*Time:?\s*(\d{2}-\d{2}-\d{4})", details, re.I)
        if closing:
            ad_rows.append((match[1], closing[1]))
    if not ad_rows:
        raise RuntimeError("KPPSC: koi ad row nahi")

    pdfs = _kppsc_pdfs(html, base)
    out = []
    for adno, last in list(dict.fromkeys(ad_rows))[:8]:
        number, year = adno.split("/")
        links = pdfs.get(f"{int(number)}/{year}", set())
        url = next(iter(links)) if len(links) == 1 else base
        quota_blob = ""
        if url != base:
            try:
                quota_blob = pdf_text(url, timeout=30)
            except Exception:
                pass
        contact = extract_contact(quota_blob[:3000])
        out.append(Job(
            title=f"KPPSC Advertisement {adno}", url=url, source="KPPSC",
            last_date=last, summary=f"KPPSC Advertisement No. {adno}, last date {last}",
            extra={"quota_blob": quota_blob[:12000], "vacancy_number": adno}, **contact,
        ).to_dict())
    return out
