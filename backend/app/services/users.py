"""Building the /me response and applying profile updates."""
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Campus, College, Company, CompanyFollow, Interest, User, VerificationRequest
from app.schemas.user import FollowedCompany, MeOut, MeUpdate, ProfileOut
from app.services.profile import (VERIFIED_ALUMNI, badge_text, get_or_create_campus, has_badge,
                                  streak_days)


def me_out(db: Session, user: User) -> MeOut:
    p = user.profile
    campus = db.get(Campus, p.campus_id) if p and p.campus_id else None
    college = db.get(College, user.college_id)
    current, best = streak_days(db, user.id)
    req = db.scalar(select(VerificationRequest).where(VerificationRequest.user_id == user.id)
                    .order_by(VerificationRequest.id.desc()).limit(1))
    return MeOut(
        id=user.id, name=user.name, email=user.email, role=user.role, verified=user.verified,
        onboarded=user.onboarded, language=user.language, digest_time=user.digest_time,
        telegram_linked=bool(user.telegram_chat_id), college=college.name if college else "",
        college_id=user.college_id,
        badge=badge_text(user, campus.name if campus else None, college.name if college else None),
        interests=sorted(i.category for i in user.interests),
        followed_companies=[FollowedCompany(id=c.id, name=c.name, slug=c.slug) for c in db.scalars(
            select(Company).join(CompanyFollow, CompanyFollow.company_id == Company.id)
            .where(CompanyFollow.user_id == user.id).order_by(Company.name))],
        profile=ProfileOut(
            type=p.type, year=p.year, branch=p.branch, campus_id=p.campus_id, campus=campus.name if campus else None,
            graduation_year=p.graduation_year, company=p.company, job_role=p.job_role, linkedin_url=p.linkedin_url,
            badges=p.badges or [], public_fields=p.public_fields or [],
        ) if p else None,
        streak=current, best_streak=best,
        verification_status="approved" if has_badge(user, VERIFIED_ALUMNI) else (req.status if req else None),
    )


def apply_update(db: Session, user: User, body: MeUpdate) -> None:
    p = user.profile
    data = body.model_dump(exclude_unset=True)

    if "campus_id" in data and data["campus_id"] is not None:
        campus = db.get(Campus, data["campus_id"])
        if not campus or campus.college_id != user.college_id:
            raise HTTPException(422, "That campus isn't part of your college.")
    if "campus_name" in data:  # typed campus name: reuse it or add it to the college
        name = (data.pop("campus_name") or "").strip()
        data["campus_id"] = get_or_create_campus(db, user.college_id, name).id if name else None

    # Students have a current year; alumni have a graduation year and job. Ignore fields that don't apply.
    student_only, alumni_only = {"year"}, {"graduation_year", "company", "job_role", "linkedin_url"}
    for field in ("year", "branch", "campus_id", "graduation_year", "company", "job_role", "linkedin_url",
                  "public_fields"):
        if field not in data:
            continue
        if p.type == "student" and field in alumni_only - {"linkedin_url"}:
            continue
        if p.type == "alumni" and field in student_only:
            continue
        setattr(p, field, data[field])

    for field in ("name", "language", "digest_time"):
        if data.get(field) is not None:
            setattr(user, field, data[field])

    if body.interests is not None:
        user.interests.clear()
        db.flush()  # delete old rows first so re-adding the same category doesn't clash
        user.interests.extend(Interest(user_id=user.id, category=c) for c in dict.fromkeys(body.interests))

    if body.followed_company_ids is not None:
        valid = set(db.scalars(select(Company.id).where(Company.id.in_(body.followed_company_ids))))
        current = set(db.scalars(select(CompanyFollow.company_id).where(CompanyFollow.user_id == user.id)))
        for cid in current - valid:
            db.delete(db.get(CompanyFollow, (user.id, cid)))
        for cid in valid - current:
            db.add(CompanyFollow(user_id=user.id, company_id=cid))

    required = ["branch", "year"] if p.type == "student" else ["branch", "graduation_year"]
    user.onboarded = all(getattr(p, f) for f in required) and bool(user.interests)
    db.commit()
