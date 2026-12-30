"""Company radar: companies (per college), follows, story↔company links, roadmap revisions."""
from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.models.news import utcnow


class Company(Base):
    """A company page. Pages are per college, because the prep roadmap is about *this* campus's process."""

    __tablename__ = "companies"
    __table_args__ = (UniqueConstraint("college_id", "slug"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    college_id: Mapped[int] = mapped_column(ForeignKey("colleges.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    slug: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(Text, default="")
    # Other names used in headlines, e.g. ["MSFT"] or ["Tata Consultancy Services"]. Matching is case-sensitive.
    aliases: Mapped[list] = mapped_column(JSON, default=list)
    # Prep roadmap: ordered stages [{"title": str, "detail": str}]
    roadmap: Mapped[list] = mapped_column(JSON, default=list)
    roadmap_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    roadmap_updated_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class CompanyFollow(Base):
    __tablename__ = "company_follows"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"), primary_key=True,
                                            index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class StoryCompany(Base):
    """A story that mentions a company, with what kind of update it is."""

    __tablename__ = "story_companies"

    story_id: Mapped[int] = mapped_column(ForeignKey("stories.id", ondelete="CASCADE"), primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"), primary_key=True,
                                            index=True)
    signal: Mapped[str] = mapped_column(String(12), default="news")  # news | hiring | internship | layoff
    in_title: Mapped[bool] = mapped_column(default=False)

    company: Mapped[Company] = relationship()


class RoadmapRevision(Base):
    """Every roadmap save is kept, so edits are attributable and reversible."""

    __tablename__ = "roadmap_revisions"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"), index=True)
    author_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    roadmap: Mapped[list] = mapped_column(JSON)
    note: Mapped[str | None] = mapped_column(String(300))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
