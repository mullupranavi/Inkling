"""Profile endpoints: GET/PUT /me, alumni verification, Telegram link codes, onboarding options."""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr, Field, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db
from app.core.security import current_user
from app.models import College, User, VerificationRequest
from app.schemas.user import AlumniVerifyIn, CampusOut, CollegeOut, MeOut, MeUpdate, OptionsOut, OtpSent
from app.services.categories import CATEGORIES
from app.services.email import EmailError, send_otp
from app.services.otp import check_otp, issue_otp
from app.services.profile import (BRANCHES, FREE_MAIL, LANGUAGES, VERIFIED_ALUMNI, add_badge, email_domain, has_badge,
                                  is_student_email)
from app.services.users import apply_update, me_out

router = APIRouter(tags=["profile"])


@router.get("/options", response_model=OptionsOut)
def options(db: Session = Depends(get_db)):
    """Choices for sign-up and onboarding forms (public): known colleges with their campuses."""
    colleges = db.scalars(select(College).order_by(College.name))
    return OptionsOut(
        colleges=[CollegeOut(id=c.id, name=c.name,
                             campuses=[CampusOut(id=k.id, name=k.name) for k in sorted(c.campuses, key=lambda k: k.name)])
                  for c in colleges],
        branches=BRANCHES, categories=CATEGORIES, languages=LANGUAGES,
    )


@router.get("/me", response_model=MeOut)
def get_me(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return me_out(db, user)


@router.put("/me", response_model=MeOut)
def update_me(body: MeUpdate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    apply_update(db, user, body)
    return me_out(db, user)


@router.post("/me/verify-alumni")
def verify_alumni(body: AlumniVerifyIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Alumni prove who they are with a work-email code, or a LinkedIn link an admin reviews."""
    if not user.profile or user.profile.type != "alumni":
        raise HTTPException(400, "Only alumni accounts need this step.")
    if has_badge(user, VERIFIED_ALUMNI):
        raise HTTPException(400, "You're already a verified alumnus.")

    if body.method == "work_email":
        if not body.work_email:
            raise HTTPException(422, "Enter your work email.")
        email = body.work_email.lower()
        dom = email_domain(email)
        if dom in FREE_MAIL or is_student_email(email, db.get(College, user.college_id)):
            raise HTTPException(422, "Use your company email. Personal and college addresses can't prove where you work.")
        code = issue_otp(db, email, "alumni_work", user.id)
        try:
            send_otp(email, code, "alumni_work")
        except EmailError as exc:
            raise HTTPException(502, str(exc)) from exc
        return OtpSent(email=email, dev_otp=code if get_settings().email_dev_mode else None)

    if not body.linkedin_url:
        raise HTTPException(422, "Add your LinkedIn profile link.")
    try:
        MeUpdate(linkedin_url=body.linkedin_url)  # reuse the URL validation
    except ValidationError as exc:
        raise HTTPException(422, exc.errors()[0]["msg"].removeprefix("Value error, ")) from exc
    pending = db.scalar(select(VerificationRequest).where(VerificationRequest.user_id == user.id,
                                                          VerificationRequest.status == "pending"))
    if pending:
        raise HTTPException(409, "Your request is already waiting for an admin. We'll verify you soon.")
    user.profile.linkedin_url = body.linkedin_url
    db.add(VerificationRequest(user_id=user.id, method="linkedin", evidence=body.linkedin_url, note=body.note))
    db.commit()
    return {"status": "pending"}


class WorkEmailConfirm(BaseModel):
    work_email: EmailStr
    code: str = Field(pattern=r"^\d{6}$")


@router.post("/me/verify-alumni/confirm", response_model=MeOut)
def confirm_work_email(body: WorkEmailConfirm, user: User = Depends(current_user), db: Session = Depends(get_db)):
    email = body.work_email.lower()
    row = check_otp(db, email, "alumni_work", body.code)
    if row.user_id != user.id:
        raise HTTPException(400, "This code belongs to a different account.")
    add_badge(user, VERIFIED_ALUMNI)
    db.add(VerificationRequest(user_id=user.id, method="work_email", evidence=email, status="approved",
                               reviewed_at=datetime.now(timezone.utc)))
    db.commit()
    return me_out(db, user)


@router.post("/me/telegram-code")
def telegram_code(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """A short-lived code the user sends to the bot as `/link 123456`."""
    code = issue_otp(db, f"tg-{user.id}@link", "telegram", user.id)
    return {"code": code, "expires_in_minutes": get_settings().otp_ttl_minutes}


@router.delete("/me/telegram")
def unlink_telegram(user: User = Depends(current_user), db: Session = Depends(get_db)):
    user.telegram_chat_id = None
    db.commit()
    return {"linked": False}
