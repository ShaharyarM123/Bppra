"""Gmail SMTP email - reminders aur important alerts ke liye (free, roz 500).

Credentials:
  - Username: config.yaml -> notifications.email.username
  - Password: bppra-agent/.env me HIRELOOM_SMTP_PASSWORD (gitignored!)
    ya direct environment variable HIRELOOM_SMTP_PASSWORD
  - Gmail App Password: myaccount.google.com/apppasswords (2FA on karke)
"""
import os
import smtplib
from email.message import EmailMessage
from pathlib import Path

ENV_FILE = Path(__file__).resolve().parent.parent / ".env"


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
    username = os.environ.get("HIRELOOM_SMTP_USER") or cfg.get("username") or ""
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


def send(cfg, subject, text):
    """(ok, message). SMTP error raise nahi hota - tuple return hota hai."""
    if not configured(cfg):
        return False, "SMTP configured nahi (config.yaml username + .env password)"
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = cfg["username"]
    msg["To"] = cfg["to"]
    msg.set_content(text)
    try:
        with smtplib.SMTP(cfg["host"], cfg["port"], timeout=25) as server:
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(cfg["username"], cfg["password"])
            server.send_message(msg)
        return True, f"email bheja -> {cfg['to']}"
    except Exception as error:  # noqa: BLE001 - koi bhi SMTP/network error
        return False, f"email fail: {error}"
