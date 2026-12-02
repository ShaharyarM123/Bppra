"""Shared job/tender data model."""
from dataclasses import dataclass, field, asdict
from typing import Optional


@dataclass
class Job:
    title: str
    url: str
    source: str
    category: str = "Other"
    posted_date: Optional[str] = None      # YYYY-MM-DD
    last_date: Optional[str] = None        # YYYY-MM-DD (apply last date)
    contact_person: Optional[str] = None
    contact_phone: Optional[str] = None
    contact_email: Optional[str] = None
    summary: str = ""
    extra: dict = field(default_factory=dict)

    def to_dict(self):
        return asdict(self)
