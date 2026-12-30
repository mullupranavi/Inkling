"""Users, profiles, interests, OTP codes, verification requests and digest opens."""
from datetime import date, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.models.news import utcnow


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)  # never shown publicly
    college_id: Mapped[int] = mapped_column(ForeignKey("colleges.id"), index=True)
    role: Mapped[str] = mapped_column(String(10), default="user")  # user | admin
    email_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    verified: Mapped[bool] = mapped_column(Boolean, default=False)  # verified student/alumnus
    language: Mapped[str] = mapped_column(String(5), default="en")  # en | te | hi
    digest_time: Mapped[str] = mapped_column(String(5), default="08:00")  # HH:MM local
    telegram_chat_id: Mapped[str | None] = mapped_column(String(64), unique=True)
    onboarded: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    profile: Mapped["UserProfile | None"] = relationship(back_populates="user", uselist=False,
                                                         cascade="all, delete-orphan")
    interests: Mapped[list["Interest"]] = relationship(cascade="all, delete-orphan")


class UserProfile(Base):
    __tablename__ = "user_profiles"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    type: Mapped[str] = mapped_column(String(10))  # student | alumni
    year: Mapped[int | None] = mapped_column(Integer)  # 1..5 for students
    branch: Mapped[str | None] = mapped_column(String(60))
    campus_id: Mapped[int | None] = mapped_column(ForeignKey("campuses.id"))
    graduation_year: Mapped[int | None] = mapped_column(Integer)
    company: Mapped[str | None] = mapped_column(String(120))
    job_role: Mapped[str | None] = mapped_column(String(120))
    linkedin_url: Mapped[str | None] = mapped_column(String(300))
    badges: Mapped[list] = mapped_column(JSON, default=list)  # earned badges, e.g. ["Top Helper"]
    # Which optional fields other users may see. Email is never public.
    public_fields: Mapped[list] = mapped_column(JSON, default=lambda: ["year", "branch", "campus", "company"])

    user: Mapped[User] = relationship(back_populates="profile")


class Interest(Base):
    __tablename__ = "interests"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    category: Mapped[str] = mapped_column(String(40), primary_key=True)


class OtpCode(Base):
    """One-time codes. Only a hash of the code is stored."""

    __tablename__ = "otp_codes"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), index=True)
    purpose: Mapped[str] = mapped_column(String(20))  # login | alumni_work | telegram
    code_hash: Mapped[str] = mapped_column(String(64))
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    used: Mapped[bool] = mapped_column(Boolean, default=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class VerificationRequest(Base):
    """Alumni verification: via work email OTP (auto) or LinkedIn + admin review."""

    __tablename__ = "verification_requests"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    method: Mapped[str] = mapped_column(String(20))  # work_email | linkedin
    evidence: Mapped[str] = mapped_column(String(300))  # work email or LinkedIn URL
    note: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(10), default="pending")  # pending | approved | rejected
    reviewed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    user: Mapped[User] = relationship(foreign_keys=[user_id])


class DigestLog(Base):
    """One row per user per (local) day they opened the digest; powers streaks."""

    __tablename__ = "digest_logs"
    __table_args__ = (UniqueConstraint("user_id", "date"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    date: Mapped[date] = mapped_column(Date)
    opened: Mapped[bool] = mapped_column(Boolean, default=True)
    channel: Mapped[str] = mapped_column(String(10), default="web")  # web | telegram
