"""
Contact person + phone number extraction (requirement:
"contact number + relevant person name" auto-extract).
"""
import re

# Pakistani phone formats: +92 3xx-xxxxxxx, 03xx-xxxxxxx,
# (081) 2446613, 081-2446613, 051-111000248 etc.
PHONE_PATTERNS = [
    r"\+92[\s\-]?3\d{2}[\s\-]?\d{7}",
    r"\b03\d{2}[\s\-]?\d{7}\b",
    r"\(0\d{2,3}\)\s?\d{7,8}",
    r"\b0\d{2,3}[\s\-]\d{7,8}\b",
    r"\b081[\s\-]?\d{7}\b",
]

# Names / designations jo contact person ho sakte hain
# (sirf contact context ke saath - warna job title ka
# "SECURITY OFFICER" false positive ban jata hai)
PERSON_PATTERNS = [
    r"(?:Mr|Mrs|Ms|Dr|Prof)\.?\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,3})",
    r"(?:for\s+(?:information|query|queries|details|inquiry)[^.\n]{0,40}?"
     r"(?:contact|reach|approach)[^.\n]{0,30}?)"
    r"([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,3})",
    r"Contact(?:\s*(?:Person|No|Number|Name))?\s*[:\-]\s*"
    r"([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,3})",
]

CONTACT_LINE_RE = re.compile(
    r"(contact|phone|telephone|cell\s*(?:no|number)?|mobile|inquiry|"
    r"queries|call\s+us|addressed to|helpline|u\.a\.n|toll\s*free)", re.I)

# Nav/menu junk jo "contact context" wali line se false-positive me aata hai
# (PPSC contact page se "Interviews Results..." jaisa)
JUNK_TOKENS = {
    "interviews", "results", "final", "recom", "menu", "home", "jobs",
    "syllabi", "download", "more", "contact", "contacts", "please",
    "enable", "javascript", "toggle", "navigation", "information", "desk",
    "for", "any", "other", "regulatory", "and", "the", "of", "to", "in",
    "on", "at", "or", "a", "an", "is", "are", "by", "with", "from",
    "online", "apply", "list", "lists", "exam", "exams", "result",
    "merit", "schedule", "syllabus", "guidance", "eligibility", "press",
    "release", "right", "useful", "links", "our", "functions", "objectives",
    "mobile", "phone", "banking", "disclaimer", "official", "note",
    "click", "here", "read", "view", "details", "visit", "website",
    "page", "section", "above", "below", "latest", "update", "updates",
    "advertisement", "appendix", "annexure", "power", "point",
}


def _junky(name: str) -> bool:
    toks = re.findall(r"[a-z]+", (name or "").lower())
    return not toks or any(t in JUNK_TOKENS for t in toks)


# Email addresses (apply ke liye HR/department email)
EMAIL_RE = re.compile(
    r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b")


def extract_phones(text: str) -> list:
    """Unique phone numbers nikalta hai (order preserved)."""
    if not text:
        return []
    found, seen = [], set()
    for pat in PHONE_PATTERNS:
        for m in re.finditer(pat, text):
            num = re.sub(r"\s+", "", m.group(0))
            key = re.sub(r"\D", "", num)
            key = key[-10:]  # last 10 digits se dedup
            if key not in seen and len(key) >= 10:
                seen.add(key)
                found.append(num)
    return found


def extract_person(text: str) -> str:
    """Contact person / relevant designation nikalta hai."""
    if not text:
        return None
    for pat in PERSON_PATTERNS:
        m = re.search(pat, text, re.I)
        if m:
            name = (m.group(1) if m.lastindex else m.group(0))
            name = re.sub(r"\s+", " ", name).strip(" .,:;-")
            if len(name) >= 3 and not _junky(name):
                return name
    # Fallback: contact keyword wali line se capitalized words
    # ya designation (Director/Manager) contact context me
    for line in text.splitlines():
        if CONTACT_LINE_RE.search(line):
            m = re.search(r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,3})\b", line)
            if m and m.group(1).lower() not in ("for more", "note that") \
                    and not _junky(m.group(0)):
                return m.group(0)
    # Last resort: "Contact ... Director (HR)" style designation
    m = re.search(
        r"(?:contact|incharge|query|information)[^.\n]{0,60}?"
        r"\b(Director(?:\s+General)?|Assistant\s+Director|"
        r"Deputy\s+Director|Manager|HR\s+Manager|Branch\s+Manager|"
        r"Secretary|Chairman|Incharge)\b", text, re.I)
    if m:
        return m.group(1)
    return None


def extract_emails(text: str) -> list:
    """Unique emails (order preserved) — image/asset wale filter."""
    if not text:
        return []
    out, seen = [], set()
    for m in EMAIL_RE.finditer(text):
        e = m.group(0).lower()
        if e.endswith((".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp")):
            continue
        if e not in seen:
            seen.add(e)
            out.append(e)
    return out


def extract_contact(text: str = None) -> dict:
    """Dono ek saath - notification ke liye.
    Sirf Job model ke compatible keys (contact_person, contact_phone,
    contact_email)."""
    phones = extract_phones(text)
    person = extract_person(text)
    emails = extract_emails(text)
    return {
        "contact_person": person,
        "contact_phone": phones[0] if phones else None,
        "contact_email": emails[0] if emails else None,
    }
