"""Passwordless auth: email a 6-digit code, exchange it for a JWT.

POST /auth/register   create an account (any college) and email a code
POST /auth/login      email a code to an existing account
POST /auth/verify-otp check the code, return a JWT
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db
from app.core.security import create_token
from app.models import College, User, UserProfile
from app.schemas.user import EmailIn, OtpSent, RegisterIn, TokenOut, VerifyOtpIn
from app.services.email import EmailError, send_otp
from app.services.otp import check_otp, issue_otp
from app.services.profile import VERIFIED_STUDENT, add_badge, get_or_create_college, is_student_email
from app.services.users import me_out

router = APIRouter(prefix="/auth", tags=["auth"])


def pilot_college(db: Session) -> College:
    """The college that owns shared data (companies). Students and alumni can be from any college."""
    college = db.scalar(select(College).where(College.name == get_settings().pilot_college_name))
    if not college:
        raise HTTPException(503, "Base data not set up yet. Run: python -m app.seed")
    return college


def _send(db: Session, email: str, user_id: int | None) -> OtpSent:
    code = issue_otp(db, email, "login", user_id)
    try:
        send_otp(email, code, "login")
    except EmailError as exc:
        raise HTTPException(502, str(exc)) from exc
    return OtpSent(email=email, dev_otp=code if get_settings().email_dev_mode else None)


@router.post("/register", response_model=OtpSent, status_code=201)
def register(body: RegisterIn, db: Session = Depends(get_db)):
    email = body.email.lower()
    if db.scalar(select(User.id).where(User.email == email)):
        raise HTTPException(409, "You already have an account with this email. Log in instead.")
    # Open to every college: the student names theirs, and a new name is added.
    college = get_or_create_college(db, body.college)
    user = User(name=body.name.strip(), email=email, college_id=college.id)
    user.profile = UserProfile(type=body.type, badges=[], public_fields=["year", "branch", "campus", "company"])
    db.add(user)
    db.commit()
    return _send(db, email, user.id)


@router.post("/login", response_model=OtpSent)
def login(body: EmailIn, db: Session = Depends(get_db)):
    email = body.email.lower()
    user = db.scalar(select(User).where(User.email == email))
    if not user:
        raise HTTPException(404, "No account uses this email yet. Sign up first.")
    return _send(db, email, user.id)


@router.post("/verify-otp", response_model=TokenOut)
def verify_otp(body: VerifyOtpIn, db: Session = Depends(get_db)):
    email = body.email.lower()
    user = db.scalar(select(User).where(User.email == email))
    if not user:
        raise HTTPException(404, "No account uses this email yet. Sign up first.")
    check_otp(db, email, "login", body.code)
    # A confirmed email lets anyone take part. A recognised college address also earns a badge.
    user.email_verified = True
    user.verified = True
    if user.profile and user.profile.type == "student" and is_student_email(email, db.get(College, user.college_id)):
        add_badge(user, VERIFIED_STUDENT)
    db.commit()
    return TokenOut(token=create_token(user.id), user=me_out(db, user))
