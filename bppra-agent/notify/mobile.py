"""Mobile push via ntfy.sh - free, bina kisi account/server ke."""
import urllib.request
from .retry_shim import notify_retry


@notify_retry
def send_ntfy(server: str, topic: str, title: str, message: str,
              priority: str = "default") -> bool:
    url = f"{server.rstrip('/')}/{topic}"
    data = message.encode("utf-8")
    req = urllib.request.Request(
        url, data=data, method="POST",
        headers={
            "Title": title.encode("utf-8", "ignore")[:200],
            "Priority": priority,
            "Tags": "briefcase,mag",
            "Content-Type": "text/plain; charset=utf-8",
        })
    with urllib.request.urlopen(req, timeout=15) as r:
        return r.status in (200, 201)
