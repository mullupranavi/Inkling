"""Profile helpers: badges, streaks, and validation lists used by onboarding."""
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import Campus, College, DigestLog, User

BRANCHES = ["CSE", "CSE (AI)", "AIE", "ECE", "EEE", "EAC", "ME", "Civil", "Chemical", "Aerospace", "Other"]
LANGUAGES = {"en": "English", "te": "Telugu", "hi": "Hindi"}

# Personal mail providers can't prove where an alumnus works.
FREE_MAIL = {"gmail.com", "googlemail.com", "yahoo.com", "yahoo.co.in", "outlook.com", "hotmail.com",
             "live.com", "icloud.com", "proton.me", "protonmail.com", "rediffmail.com", "aol.com", "zoho.com"}


def ordinal(n: int) -> str:
    return {1: "1st", 2: "2nd", 3: "3rd"}.get(n, f"{n}th")


VERIFIED_STUDENT = "Verified student"   # signed up with a recognised college email
VERIFIED_ALUMNI = "Verified alumni"     # work-email code or admin-approved LinkedIn


def college_label(college_name: str | None, campus_name: str | None) -> str | None:
    """"Amrita Vishwa Vidyapeetham, Amaravati" or just the college."""
    if not college_name:
        return None
    return f"{college_name}, {campus_name}" if campus_name else college_name


def badge_text(user: User, campus_name: str | None, college_name: str | None = None) -> str | None:
    """e.g. "3rd yr · CSE · Amrita Vishwa Vidyapeetham, Amaravati" or "Alumni 2025 · IIT Madras · Zscaler"."""
    p = user.profile
    if not p:
        return None
    where = college_label(college_name, campus_name) or campus_name
    if p.type == "student":
        parts = [f"{ordinal(p.year)} yr" if p.year else None, p.branch, where]
    else:
        parts = [f"Alumni {p.graduation_year}" if p.graduation_year else "Alumni", college_name, p.company]
    return " · ".join(x for x in parts if x)


def has_badge(user: User, badge: str) -> bool:
    return bool(user.profile and badge in (user.profile.badges or []))


def add_badge(user: User, badge: str) -> None:
    if user.profile and badge not in (user.profile.badges or []):
        user.profile.badges = [*(user.profile.badges or []), badge]  # reassign so JSON change is saved


def clean_name(name: str) -> str:
    return " ".join(name.split())


def get_or_create_college(db: Session, name: str) -> College:
    """Find a college by name (case-insensitive) or add it. Anyone can name their college."""
    name = clean_name(name)
    college = db.scalar(select(College).where(func.lower(College.name) == name.lower()))
    if not college:
        college = College(name=name, student_email_domains="")
        db.add(college)
        db.flush()
    return college


def get_or_create_campus(db: Session, college_id: int, name: str) -> Campus:
    name = clean_name(name)
    campus = db.scalar(select(Campus).where(Campus.college_id == college_id, func.lower(Campus.name) == name.lower()))
    if not campus:
        campus = Campus(college_id=college_id, name=name)
        db.add(campus)
        db.flush()
    return campus


def email_domain(email: str) -> str:
    return email.rsplit("@", 1)[-1].lower().strip()


def is_student_email(email: str, college: College) -> bool:
    domains = [d.strip().lower() for d in (college.student_email_domains or "").split(",") if d.strip()]
    dom = email_domain(email)
    return any(dom == d or dom.endswith("." + d) for d in domains)


def local_today() -> date:
    return datetime.now(ZoneInfo(get_settings().timezone)).date()


def record_open(db: Session, user_id: int, channel: str = "web") -> None:
    """Mark today's digest as opened (idempotent per user per local day)."""
    today = local_today()
    exists = db.scalar(select(DigestLog.id).where(DigestLog.user_id == user_id, DigestLog.date == today))
    if not exists:
        db.add(DigestLog(user_id=user_id, date=today, channel=channel))
        db.commit()


def streak_days(db: Session, user_id: int, today: date | None = None) -> tuple[int, int]:
    """(current streak, best streak). A streak survives until the end of the day after the last open."""
    today = today or local_today()
    days = sorted(set(db.scalars(select(DigestLog.date).where(DigestLog.user_id == user_id))), reverse=True)
    if not days:
        return 0, 0
    best = run = 1
    for a, b in zip(days, days[1:]):
        run = run + 1 if a - b == timedelta(days=1) else 1
        best = max(best, run)
    current = 0
    if days[0] >= today - timedelta(days=1):
        current = 1
        for a, b in zip(days, days[1:]):
            if a - b != timedelta(days=1):
                break
            current += 1
    return current, best
