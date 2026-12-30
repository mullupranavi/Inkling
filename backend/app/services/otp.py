"""Issue and check one-time codes (login, alumni work email, Telegram linking)."""
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_otp, new_otp
from app.models import OtpCode


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def issue_otp(db: Session, email: str, purpose: str, user_id: int | None = None) -> str:
    """Create a fresh code (invalidating older ones). Enforces a resend cooldown."""
    s = get_settings()
    email = email.lower()
    now = datetime.now(timezone.utc)
    last = db.scalar(select(OtpCode).where(OtpCode.email == email, OtpCode.purpose == purpose)
                     .order_by(OtpCode.id.desc()).limit(1))
    if last and not last.used and (now - _aware(last.created_at)).total_seconds() < s.otp_resend_seconds:
        wait = s.otp_resend_seconds - int((now - _aware(last.created_at)).total_seconds())
        raise HTTPException(429, f"A code was just sent. You can ask for a new one in {wait} seconds.")
    db.execute(update(OtpCode).where(OtpCode.email == email, OtpCode.purpose == purpose,
                                     OtpCode.used.is_(False)).values(used=True))
    code = new_otp()
    db.add(OtpCode(email=email, purpose=purpose, user_id=user_id, code_hash=hash_otp(code, email),
                   expires_at=now + timedelta(minutes=s.otp_ttl_minutes)))
    db.commit()
    return code


def check_otp(db: Session, email: str, purpose: str, code: str) -> OtpCode:
    """Return the matching code row (marked used) or raise a clear 400."""
    s = get_settings()
    email = email.lower()
    row = db.scalar(select(OtpCode).where(OtpCode.email == email, OtpCode.purpose == purpose,
                                          OtpCode.used.is_(False)).order_by(OtpCode.id.desc()).limit(1))
    if not row or _aware(row.expires_at) < datetime.now(timezone.utc):
        raise HTTPException(400, "This code has expired. Ask for a new one.")
    if row.attempts >= s.otp_max_attempts:
        raise HTTPException(400, "Too many wrong tries. Ask for a new code.")
    if row.code_hash != hash_otp(code.strip(), email):
        row.attempts += 1
        db.commit()
        left = s.otp_max_attempts - row.attempts
        raise HTTPException(400, f"That code is wrong. {left} {'try' if left == 1 else 'tries'} left.")
    row.used = True
    db.commit()
    return row


def find_code_any_email(db: Session, purpose: str, code: str) -> OtpCode | None:
    """For Telegram linking, where the bot only knows the code. Codes are short-lived and single-use."""
    now = datetime.now(timezone.utc)
    for row in db.scalars(select(OtpCode).where(OtpCode.purpose == purpose, OtpCode.used.is_(False))):
        if _aware(row.expires_at) >= now and row.code_hash == hash_otp(code.strip(), row.email):
            row.used = True
            db.commit()
            return row
    return None
