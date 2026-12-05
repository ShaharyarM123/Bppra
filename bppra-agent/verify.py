"""Email verification — alert rules aur subscription se pehle 1-minute code.

Flow:
  1. Visitor email dalega -> POST /alerts/verify/send -> 6-digit code uske
     inbox me (Brevo/Gmail SMTP), 60 second ki expiry, 5 attempts max.
  2. Code milte hi -> POST /alerts/verify/check -> random token milta hai
     (browser me localStorage me save hota hai).
  3. Rule/subscribe banate waqt token bhejna zaroori hai — bagair verify kiye
     koi rule nahi banta, koi subscription nahi hota.
  4. Unsubscribe/delete par email DB se poori tarah forget ho jata hai ->
     dobara use karne ke liye naya code verify karna parega.

Brevo (Sendinblue, free ~300/day) configured ho to us se, warna Gmail SMTP.
"""
import secrets
from datetime import datetime, timedelta, timezone

import storage
from notify import emailer

CODE_TTL_SECONDS = 60      # code ki expiry — sirf 1 minute
MAX_ATTEMPTS = 5           # galti code ki zyada tries nahi
RESEND_COOLDOWN = 60       # ek email par bar-bar code na jaye (bombing rok)


def _now():
    return datetime.now(timezone.utc)


def _iso(moment):
    return moment.isoformat(timespec="seconds")


def _parse(value):
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None


def request_code(config, email):
    """6-digit code generate karke email par bhejta hai.

    Returns {ok, expires_in}. Cooldown (60s) par dobara send nahi hota —
    lekin UI "code sent" hi dikhata hai (pehla code abhi bhi valid hai).
    """
    email = str(email or "").strip().lower()
    if not emailer.valid_email(email):
        raise ValueError("invalid email address format")
    now = _now()
    with storage.connect() as conn:
        row = conn.execute(
            "SELECT last_sent_at FROM email_verifications WHERE email=?",
            (email,),
        ).fetchone()
        last = _parse(row[0]) if row else None
        if last and (now - last).total_seconds() < RESEND_COOLDOWN:
            # cooldown — code dobara nahi bheja, pehla hi valid hai
            return {"ok": True, "expires_in": CODE_TTL_SECONDS,
                    "resent": False}
        code = f"{secrets.randbelow(1000000):06d}"
        conn.execute(
            """INSERT INTO email_verifications
                 (email, code, expires_at, attempts, last_sent_at,
                  token, verified_at, created_at)
               VALUES (?,?,?,?,?, '', NULL, ?)
               ON CONFLICT(email) DO UPDATE SET
                 code=excluded.code, expires_at=excluded.expires_at,
                 attempts=0, last_sent_at=excluded.last_sent_at,
                 token='', verified_at=NULL""",
            (email, code, _iso(now + timedelta(seconds=CODE_TTL_SECONDS)),
             0, _iso(now), _iso(now)),
        )
    cfg = emailer.smtp_config(config)
    if not emailer.configured(cfg):
        raise ValueError("email not configured on the server "
                         "(set SMTP in .env)")
    ok, message = emailer.send(
        cfg,
        f"HireLoom verification code: {code}",
        "\n".join([
            "Your HireLoom verification code:",
            "",
            f"    {code}",
            "",
            f"It expires in {CODE_TTL_SECONDS // 60} minute. Do not share it.",
            "",
            "If you did not request this, ignore this email.",
            "",
            "— HireLoom",
        ]),
        to=email,
    )
    if not ok:
        raise ValueError(f"could not send verification code: {message}")
    return {"ok": True, "expires_in": CODE_TTL_SECONDS, "resent": True}


def confirm(email, code):
    """Code check karke email verify karta hai. Returns {ok, token}."""
    email = str(email or "").strip().lower()
    code = str(code or "").strip()
    if not emailer.valid_email(email):
        raise ValueError("invalid email address format")
    if not (code.isdigit() and len(code) == 6):
        raise ValueError("enter the 6-digit code")
    now = _now()
    error = token = None
    # NOTE: raise andar nahi — `with conn` exception par rollback kar deta
    # (attempts counter save nahi hota). Pehle commit, phir error bahar.
    with storage.connect() as conn:
        row = conn.execute(
            "SELECT code, expires_at, attempts FROM email_verifications"
            " WHERE email=?",
            (email,),
        ).fetchone()
        if not row or not row[0]:
            error = "no code requested for this email — send one first"
        else:
            attempts = int(row[2] or 0)
            if attempts >= MAX_ATTEMPTS:
                error = "too many wrong attempts — request a new code"
            elif not secrets.compare_digest(str(row[0]), code):
                conn.execute(
                    "UPDATE email_verifications SET attempts=attempts+1"
                    " WHERE email=?",
                    (email,),
                )
                left = MAX_ATTEMPTS - attempts - 1
                error = (f"wrong code ({left} attempt"
                         f"{'s' if left != 1 else ''} left)")
            else:
                expires = _parse(row[1])
                if not expires or now > expires:
                    error = "code expired — request a new one"
                else:
                    token = secrets.token_urlsafe(24)
                    conn.execute(
                        """UPDATE email_verifications
                           SET token=?, verified_at=?, code='', attempts=0
                           WHERE email=?""",
                        (token, _iso(now), email),
                    )
    if error:
        raise ValueError(error)
    return {"ok": True, "token": token}


def is_verified(email, token):
    """Rule/subscribe ke liye — email sach me verify hua hai?"""
    email = str(email or "").strip().lower()
    token = str(token or "")
    if not email or not token:
        return False
    with storage.connect() as conn:
        row = conn.execute(
            "SELECT token, verified_at FROM email_verifications"
            " WHERE email=?",
            (email,),
        ).fetchone()
    return bool(row and row[1] and secrets.compare_digest(str(row[0]), token))


def require(email, token, what="this"):
    """Verification check — fail par ValueError (400 me jaata hai)."""
    if not emailer.valid_email(str(email or "").strip()):
        raise ValueError("enter a valid email address")
    if not is_verified(email, token):
        raise ValueError(f"verify your email first — enter the 6-digit code"
                         f" we sent for {str(email).strip().lower()}")


def forget(email):
    """Email poori tarah DB se hatao (unsubscribe/delete ke baad)."""
    email = str(email or "").strip().lower()
    if not email:
        return False
    with storage.connect() as conn:
        return conn.execute(
            "DELETE FROM email_verifications WHERE email=?", (email,),
        ).rowcount == 1
