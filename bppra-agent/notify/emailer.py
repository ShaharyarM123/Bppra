"""SMTP email — alerts, verification codes aur digests ke liye.

Credentials (Brevo > Gmail, dono supported):
  - Brevo (Sendinblue, free ~300/day): .env me
      HIRELOOM_BREVO_USER     = aapka Brevo account email
      HIRELOOM_BREVO_PASSWORD = Brevo SMTP key (Settings -> SMTP)
    Set ho to sari emails smtp-relay.brevo.com se jayengi.
  - Gmail fallback (free roz 500):
      HIRELOOM_SMTP_USER + HIRELOOM_SMTP_PASSWORD (Gmail App Password)
    ya config.yaml -> notifications.email.username
"""
import os
import re
import smtplib
from email.message import EmailMessage
from pathlib import Path

ENV_FILE = Path(__file__).resolve().parent.parent / ".env"

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")


def valid_email(text):
    """Basic email format check — subscribe/verification validation ke liye."""
    return bool(text and len(text) <= 254 and EMAIL_RE.match(text.strip()))


def _dotenv():
    """Simple .env reader (python-dotenv ki zaroorat nahi)."""
    values = {}
    try:
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            values[key.strip()] = value.strip().strip('"').strip("'")
    except OSError:
        pass
    return values


def smtp_config(config):
    cfg = ((config.get("notifications") or {}).get("email")) or {}
    env = _dotenv()
    # Brevo (Sendinblue) pehle — set ho to usi se jayegi, warna Gmail.
    brevo_user = (os.environ.get("HIRELOOM_BREVO_USER")
                  or env.get("HIRELOOM_BREVO_USER") or "")
    brevo_pass = (os.environ.get("HIRELOOM_BREVO_PASSWORD")
                  or env.get("HIRELOOM_BREVO_PASSWORD") or "")
    if brevo_user and brevo_pass:
        return {
            "enabled": bool(cfg.get("enabled", True)),
            "host": "smtp-relay.brevo.com",
            "port": 587,
            "username": brevo_user,
            "password": brevo_pass,
            "to": cfg.get("to") or brevo_user,
        }
    username = (os.environ.get("HIRELOOM_SMTP_USER")
                or env.get("HIRELOOM_SMTP_USER")
                or cfg.get("username") or "")
    password = (os.environ.get("HIRELOOM_SMTP_PASSWORD")
                or env.get("HIRELOOM_SMTP_PASSWORD")
                or cfg.get("password") or "")
    return {
        "enabled": bool(cfg.get("enabled", True)),
        "host": cfg.get("host") or "smtp.gmail.com",
        "port": int(cfg.get("port") or 587),
        "username": username,
        "password": password,
        "to": cfg.get("to") or username,
    }


def configured(cfg):
    return bool(cfg["enabled"] and cfg["host"] and cfg["username"]
                and cfg["password"] and cfg["to"])


def send(cfg, subject, text, to=None):
    """(ok, message). SMTP error raise nahi hota - tuple return hota hai.

    to=None -> config ka fixed `to`; warna dynamic recipient (subscribers).
    """
    if not configured(cfg):
        return False, "SMTP not configured (set config.yaml username + .env password)"
    recipient = (to or cfg["to"] or "").strip()
    if not valid_email(recipient):
        return False, f"invalid recipient email: {recipient!r}"
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = cfg["username"]
    msg["To"] = recipient
    msg.set_content(text)
    try:
        with smtplib.SMTP(cfg["host"], cfg["port"], timeout=25) as server:
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(cfg["username"], cfg["password"])
            server.send_message(msg)
        return True, f"email sent -> {recipient}"
    except Exception as error:  # noqa: BLE001 - koi bhi SMTP/network error
        return False, f"email failed: {error}"
