"""
Filters: date range + category match + Balochistan eligibility
(quota/domicile check for Punjab/KPK/Federal ads).
"""
import re
from datetime import datetime, timedelta, date


# ---------------- DATE ----------------

def _parse_date(s):
    """Many formats -> date or None (robust)."""
    if not s:
        return None
    s = str(s).strip()
    # ISO / YYYY-MM-DD (timestamps ke saath bhi)
    m = re.match(r"^(\d{4}-\d{2}-\d{2})", s)
    if m:
        try:
            return date.fromisoformat(m.group(1))
        except ValueError:
            pass
    # DD-MM-YYYY / DD/MM/YYYY (poori string)
    for f in ("%d-%m-%Y", "%d/%m/%Y", "%B %d, %Y", "%d %B %Y",
              "%b %d, %Y", "%d %b %Y", "%d-%b-%Y"):
        try:
            return datetime.strptime(s, f).date()
        except ValueError:
            continue
    # RFC822 (Google News pubDate)
    try:
        return datetime.strptime(s[:16], "%a, %d %b %Y").date()
    except ValueError:
        pass
    # agar text me hi kahi date mil jaye
    m = re.search(r"\b(\d{1,2})[-/ ]([A-Za-z]{3,9})[-/ ](\d{4})\b", s)
    if m:
        for f in ("%d-%b-%Y", "%d %B %Y", "%d-%B-%Y"):
            try:
                return datetime.strptime(
                    f"{m.group(1)}-{m.group(2)}-{m.group(3)}", f).date()
            except ValueError:
                continue
    m = re.search(r"\b(\d{1,2})[-/](\d{1,2})[-/](\d{4})\b", s)
    if m:
        try:
            return date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
        except ValueError:
            pass
    return None


def parse_date(s):
    return _parse_date(s)


def date_window(cfg_filters):
    """(from_date, to_date) tuple - default last N days. If default_days <= 0, no lower bound."""
    f = cfg_filters or {}
    to_d = _parse_date(f.get("date_to")) or date.today()
    from_d = _parse_date(f.get("date_from"))
    if not from_d:
        days = int(f.get("default_days", 0))
        if days > 0:
            from_d = to_d - timedelta(days=days)
        else:
            from_d = None
    return from_d, to_d


def in_date_range(posted, last_date, from_d, to_d):
    """
    Job window me hai?
    - agar from_d None hai toh tamam jobs keep karein
    - posted date window me -> keep
    - last_date (closing) window start tak open hai -> keep
      (13 Nov ka ad jiska last date 29 Nov hai = abhi bhi active)
    - last_date aaj ya future me hai -> keep
    - dono unknown -> keep (miss nahi karna)
    - posted future -> keep
    """
    if from_d is None:
        return True
    p = _parse_date(posted)
    l = _parse_date(last_date)
    if p and from_d <= p <= to_d:
        return True
    if l and l >= from_d:
        return True
    if l and l >= date.today():
        return True
    if p is None and l is None:
        return True
    if p and p > to_d:
        return True
    return False


# ---------------- CATEGORY ----------------

def match_category(text, categories: dict) -> str:
    """Pehla matching category label (sab categories enabled hain,
    koi exclude nahi - sirf tagging)."""
    low = (text or "").lower()
    for name, keywords in (categories or {}).items():
        for kw in keywords or []:
            if re.search(r"(?<!\w)" + re.escape(kw.lower()) + r"(?!\w)", low):
                return name
    return "Other"


# ---------------- BALOCHISTAN ELIGIBILITY (quota) ----------------

_PROVINCE = (
    r"balochistan|punjab|sindh|khyber\s+pakhtunkhwa|kpk|ajk|"
    r"gilgit(?:[\s-]+baltistan)?"
)
# Require an eligibility term. A location or employer name is insufficient.
PROVINCE_BEFORE_RULE = re.compile(
    rf"\b(?P<province>{_PROVINCE})\b\s*(?:[-–]\s*)?(?:domicile|quota)\b", re.I
)
PROVINCE_AFTER_RULE = re.compile(
    rf"\b(?:domicil(?:e|ed)\s+(?:of|in|from)|domicile|quota)\s*"
    rf"(?:[:=]\s*)?\(?\s*(?:the\s+|all\s+|province\s+of\s+)*(?P<province>{_PROVINCE})\b", re.I
)
EXCLUSIVE_PROVINCE_RULE = re.compile(
    rf"\b(?:only\s+(?:the\s+)?(?P<before>{_PROVINCE})\b\s*"
    rf"(?:province\s+)?(?:domicile|quota)|(?P<after>{_PROVINCE})\b\s*"
    rf"(?:(?:province|domicile|quota)\s+)?only)\b", re.I
)
NO_BALOCHISTAN_QUOTA = re.compile(
    r"\b(?:no|zero)\s+balochistan\s+(?:seats?|quota)\b|"
    r"\bbalochistan\s+(?:seats?|quota)\s*[:=]\s*(?:0\b|nil\b|none\b|n/a\b)", re.I
)
OPEN_RE = re.compile(
    r"\ball[\s-]+pakistan\b|\bany\s+province\b|\ball\s+provinces\b|"
    r"\bwithout\s+(?:any\s+)?domicile\b|\bpakistan[\s-]+wide\b", re.I
)


def quota_status(text: str) -> str:
    """Classify explicit eligibility evidence from the vacancy or advertisement."""
    text = NO_BALOCHISTAN_QUOTA.sub(" ", text or "")
    provinces = {
        match["province"].lower()
        for pattern in (PROVINCE_BEFORE_RULE, PROVINCE_AFTER_RULE)
        for match in pattern.finditer(text)
    }
    exclusive = {
        (match["before"] or match["after"]).lower()
        for match in EXCLUSIVE_PROVINCE_RULE.finditer(text)
    }
    open_all = bool(OPEN_RE.search(text))
    balochistan = "balochistan" in provinces or "balochistan" in exclusive
    other_provinces = (provinces | exclusive) - {"balochistan"}

    if exclusive and "balochistan" not in exclusive:
        return "unknown" if balochistan else "blocked"
    if balochistan or open_all:
        return "eligible"
    if other_provinces:
        if re.search(r"\bopen\s+merit\b", text, re.I):
            return "unknown"
        return "blocked"
    return "unknown"


def eligible_for_balochistan(text: str, cfg_filters: dict) -> tuple:
    """
    (show: bool, note: str)
    config:
      balochistan_eligible_only: true  -> blocked skip
      notify_on_unknown_quota: true    -> unknown bhi dikhao
    """
    f = cfg_filters or {}
    status = quota_status(text)
    if status == "eligible":
        return True, "Balochistan eligible"
    if status == "blocked":
        if f.get("balochistan_eligible_only", True):
            return False, "Other-province domicile only"
        return True, "Domicile check karein"
    # unknown
    if f.get("notify_on_unknown_quota", True):
        return True, "Quota verify karein"
    return False, "Quota unknown"
