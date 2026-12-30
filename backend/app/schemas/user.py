"""Request/response models for auth and profile."""
import re
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.services.categories import CATEGORIES
from app.services.profile import BRANCHES, LANGUAGES

_TIME = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


class RegisterIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    type: Literal["student", "alumni"]
    college: str = Field(min_length=2, max_length=200)  # any college; new names are added


class EmailIn(BaseModel):
    email: EmailStr


class VerifyOtpIn(BaseModel):
    email: EmailStr
    code: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")


class OtpSent(BaseModel):
    sent: bool = True
    email: str
    dev_otp: str | None = None  # only in development without SMTP, to make local testing easy


class ProfileOut(BaseModel):
    type: str
    year: int | None
    branch: str | None
    campus_id: int | None
    campus: str | None
    graduation_year: int | None
    company: str | None
    job_role: str | None
    linkedin_url: str | None
    badges: list[str]
    public_fields: list[str]


class FollowedCompany(BaseModel):
    id: int
    name: str
    slug: str


class MeOut(BaseModel):
    id: int
    name: str
    email: str
    role: str
    verified: bool
    onboarded: bool
    language: str
    digest_time: str
    telegram_linked: bool
    college: str
    college_id: int
    badge: str | None
    interests: list[str]
    followed_companies: list[FollowedCompany] = []
    profile: ProfileOut | None
    streak: int
    best_streak: int
    verification_status: str | None  # pending | approved | rejected (alumni)


class TokenOut(BaseModel):
    token: str
    user: MeOut


class MeUpdate(BaseModel):
    """Onboarding and settings. Every field optional so the same endpoint serves both."""

    name: str | None = Field(None, min_length=2, max_length=120)
    year: int | None = Field(None, ge=1, le=5)
    branch: str | None = None
    campus_id: int | None = None
    campus_name: str | None = Field(None, max_length=120)  # free text; added to the college if new
    graduation_year: int | None = Field(None, ge=1990, le=2035)
    company: str | None = Field(None, max_length=120)
    job_role: str | None = Field(None, max_length=120)
    linkedin_url: str | None = Field(None, max_length=300)
    interests: list[str] | None = None
    followed_company_ids: list[int] | None = Field(None, max_length=50)
    language: str | None = None
    digest_time: str | None = None
    public_fields: list[Literal["year", "branch", "campus", "company", "job_role", "linkedin"]] | None = None

    @field_validator("branch")
    @classmethod
    def _branch(cls, v):
        if v is not None and v not in BRANCHES:
            raise ValueError(f"Pick one of: {', '.join(BRANCHES)}")
        return v

    @field_validator("interests")
    @classmethod
    def _interests(cls, v):
        if v is not None:
            bad = [c for c in v if c not in CATEGORIES]
            if bad:
                raise ValueError(f"Unknown interest: {bad[0]}")
        return v

    @field_validator("language")
    @classmethod
    def _lang(cls, v):
        if v is not None and v not in LANGUAGES:
            raise ValueError("Language must be en, te or hi")
        return v

    @field_validator("digest_time")
    @classmethod
    def _time(cls, v):
        if v is not None and not _TIME.match(v):
            raise ValueError("Use HH:MM, 24-hour")
        return v

    @field_validator("linkedin_url")
    @classmethod
    def _linkedin(cls, v):
        if v and not re.match(r"^https://(www\.|[a-z]{2}\.)?linkedin\.com/in/[\w\-%.]+/?$", v):
            raise ValueError("Use your public profile link, like https://www.linkedin.com/in/your-name")
        return v


class AlumniVerifyIn(BaseModel):
    method: Literal["work_email", "linkedin"]
    work_email: EmailStr | None = None
    linkedin_url: str | None = None
    note: str | None = Field(None, max_length=500)


class CampusOut(BaseModel):
    id: int
    name: str


class CollegeOut(BaseModel):
    id: int
    name: str
    campuses: list[CampusOut]


class OptionsOut(BaseModel):
    """Everything the sign-up and onboarding forms need to render their choices."""

    colleges: list[CollegeOut]
    branches: list[str]
    categories: list[str]
    languages: dict[str, str]
