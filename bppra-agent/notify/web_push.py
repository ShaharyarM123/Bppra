"""Browser subscriptions and VAPID-signed Web Push."""
import argparse
import base64
import binascii
import hashlib
import hmac
import json
import os
import re
from pathlib import Path
from urllib.parse import urlsplit

import storage


def key_path():
    return Path(os.environ.get("HIRELOOM_VAPID_KEY_FILE") or
                storage.DB_PATH.parent / "web_push_vapid.pem")


def public_key():
    if not key_path().is_file():
        return None
    from cryptography.hazmat.primitives import serialization

    key = serialization.load_pem_private_key(key_path().read_bytes(), password=None)
    point = key.public_key().public_bytes(
        serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    return base64.urlsafe_b64encode(point).decode("ascii").rstrip("=")


def init_key():
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ec

    path = key_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    key = ec.generate_private_key(ec.SECP256R1())
    data = key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    )
    try:
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        public_key()
        print("Existing Web Push key retained.")
        return
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(data)
    print("Web Push key generated.")


def valid_endpoint(endpoint):
    if not isinstance(endpoint, str) or not re.fullmatch(r"[\x21-\x7e]{1,2048}", endpoint):
        return False
    try:
        url = urlsplit(endpoint)
    except ValueError:
        return False
    if url.scheme != "https" or url.netloc != url.hostname or url.fragment:
        return False
    host = url.hostname or ""
    if host == "fcm.googleapis.com":
        return url.path.startswith(("/fcm/send/", "/wp/"))
    if host == "updates.push.services.mozilla.com":
        return url.path.startswith("/wpush/")
    if host == "web.push.apple.com" or host.endswith(".push.apple.com"):
        return url.path.startswith("/Q") or url.path.startswith("/push/") or len(url.path) > 30
    return (host.endswith(".notify.windows.com") and url.path in ("/", "/w/")
            and url.query.startswith("token="))


def _decode(value, size):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]+={0,2}", value):
        raise ValueError("Invalid subscription key")
    try:
        decoded = base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))
    except (ValueError, binascii.Error):
        raise ValueError("Invalid subscription key") from None
    if len(decoded) != size:
        raise ValueError("Invalid subscription key length")
    return decoded


def _subscription(payload):
    subscription = payload.get("subscription")
    if not isinstance(subscription, dict):
        raise ValueError("Push subscription required")
    endpoint = subscription.get("endpoint")
    if not valid_endpoint(endpoint):
        raise ValueError("Unsupported browser push endpoint")
    keys = subscription.get("keys")
    if not isinstance(keys, dict):
        raise ValueError("Subscription keys required")
    p256dh, auth = keys.get("p256dh"), keys.get("auth")
    point = _decode(p256dh, 65)
    _decode(auth, 16)
    from cryptography.hazmat.primitives.asymmetric import ec

    ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), point)
    return hashlib.sha256(endpoint.encode("ascii")).hexdigest(), endpoint, p256dh, auth


def register(payload):
    identifier, endpoint, p256dh, auth = _subscription(payload)
    with storage.connect() as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute("SELECT auth FROM push_subscriptions WHERE id=?",
                           (identifier,)).fetchone()
        if row and not hmac.compare_digest(row[0].rstrip("="), auth.rstrip("=")):
            raise ValueError("Subscription credentials do not match")
        conn.execute(
            """INSERT INTO push_subscriptions (id, endpoint, p256dh, auth)
               VALUES (?, ?, ?, ?) ON CONFLICT(id) DO UPDATE SET p256dh=excluded.p256dh""",
            (identifier, endpoint, p256dh.rstrip("="), auth.rstrip("=")),
        )


def unregister(payload):
    identifier, _, _, auth = _subscription(payload)
    with storage.connect() as conn:
        conn.execute("DELETE FROM push_subscriptions WHERE id=? AND auth=?",
                     (identifier, auth.rstrip("=")))


def send(recipient, alert, tag):
    """Return sent, retry, or discard. Expired browser subscriptions are removed."""
    from pywebpush import WebPushException, webpush
    from requests import RequestException, Session

    class PushSession(Session):
        def post(self, url, *args, **kwargs):
            return super().post(url, *args, allow_redirects=False, **kwargs)

    with storage.connect() as conn:
        row = conn.execute(
            "SELECT endpoint, p256dh, auth FROM push_subscriptions WHERE id=?",
            (recipient,),
        ).fetchone()
    if not row or not valid_endpoint(row[0]):
        return "discard"
    if not key_path().is_file():
        return "retry"
    endpoint, p256dh, auth = row
    subscription = {"endpoint": endpoint, "keys": {"p256dh": p256dh, "auth": auth}}
    subject = os.environ.get("HIRELOOM_VAPID_SUBJECT", "mailto:hireloom@localhost")
    try:
        with PushSession() as session:
            response = webpush(
                subscription_info=subscription,
                data=json.dumps(alert, ensure_ascii=False),
                vapid_private_key=str(key_path()), vapid_claims={"sub": subject},
                ttl=86400, timeout=8, headers={"Topic": tag},
                requests_session=session,
            )
        status = response.status_code
    except WebPushException as error:
        status = error.response.status_code if error.response is not None else 0
    except RequestException:
        return "retry"
    if 200 <= status < 300:
        return "sent"
    if status in (404, 410):
        with storage.connect() as conn:
            conn.execute("DELETE FROM push_subscriptions WHERE id=?", (recipient,))
        return "discard"
    print(f"  [web-push] Provider response: {status or 'unknown'}")
    return "retry" if status in (0, 401, 403, 408, 429) or status >= 500 else "discard"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["init"])
    parser.parse_args()
    init_key()
