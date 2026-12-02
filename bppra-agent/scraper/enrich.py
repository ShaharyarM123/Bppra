"""
Detail page ya JD PDF se APPLY INFO nikalta hai:
HR naam, phone number, department email.
Aur uske baad source ka official contact (helpline/email) fallback.
Sirf nayi jobs ke liye (cap ke saath) — har job ka detail fetch hota hai.
"""
from .gov import fetch_text, pdf_text, _strip
from .extractor import extract_contact, _junky


def enrich_job(job: dict, timeout: int = 20) -> dict:
    """job["url"] ka content padh kar contact_person/phone/email bharta hai.
    Fail hone par official source contact fallback. Koi crash nahi."""
    # DB/scraper se aaya person junk nikal do (validate)
    if job.get("contact_person") and _junky(job["contact_person"]):
        job["contact_person"] = None
    if job.get("contact_phone") and job.get("contact_email"):
        return job  # pehle se complete (person chhota mota ho toh chalega)
    url = job.get("url") or ""

    # --- 1. job ka detail page / JD PDF ---
    text = ""
    if url.startswith("http"):
        try:
            if url.lower().split("?")[0].endswith(".pdf"):
                text = pdf_text(url, timeout=40)
            else:
                text = _strip(fetch_text(url, timeout=timeout))
        except Exception:
            text = ""
    if text and len(text) >= 40:
        c = extract_contact(text)
        job["contact_person"] = job.get("contact_person") or c["contact_person"]
        job["contact_phone"] = job.get("contact_phone") or c["contact_phone"]
        job["contact_email"] = job.get("contact_email") or c["contact_email"]

    # --- 2. official fallback: commission ka helpline/email ---
    if not (job.get("contact_phone") and job.get("contact_email")):
        from .contacts import source_contact
        sc = source_contact(job.get("source") or "")
        job["contact_phone"] = job.get("contact_phone") or sc["contact_phone"]
        job["contact_email"] = job.get("contact_email") or sc["contact_email"]
    return job
