"""
Har source ka OFFICIAL contact (apply info fallback) — job ke detail me
phone/email na mile toh commission ka helpline/email lag jata hai.
Har source ke liye process me EK BAAR fetch (cache).
"""
from .gov import fetch_text, _strip
from .extractor import extract_phones, extract_emails

# source -> official pages (verified: inhi se phones/emails aate hain)
PAGES = {
    "FPSC": ["https://fpsc.gov.pk/"],
    "NJP": ["https://njp.gov.pk/", "https://njp.gov.pk/helpdesk"],
    "PPSC": ["https://ppsc.gop.pk/ContactUs.aspx"],
    "BPSC": ["https://bpsc.gob.pk/BPSC/pages?contact"],
    "KPPSC": ["https://kppsc.gov.pk/", "https://www.kppsc.gov.pk/contacts/"],
    "JobsCenter": [],
    "BPPRA Official": [],
    "Google News": [],
    "WebSearch": [],
}

_cache = {}


def source_contact(source: str) -> dict:
    """{contact_phone, contact_email} — cached per process."""
    if source in _cache:
        return _cache[source]
    out = {"contact_phone": None, "contact_email": None}
    for url in PAGES.get(source, []):
        try:
            t = _strip(fetch_text(url, timeout=15))
        except Exception:
            continue
        if not out["contact_phone"]:
            ph = extract_phones(t)
            out["contact_phone"] = ph[0] if ph else None
        if not out["contact_email"]:
            em = extract_emails(t)
            out["contact_email"] = em[0] if em else None
        if out["contact_phone"] and out["contact_email"]:
            break
    _cache[source] = out
    return out
