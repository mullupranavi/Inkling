"""Colleges and campuses. Everything user-facing hangs off a college_id (multi-college from day one)."""
from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base


class College(Base):
    __tablename__ = "colleges"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), unique=True)
    # Comma-separated email domain suffixes that prove someone is a current student.
    student_email_domains: Mapped[str] = mapped_column(String(300), default="")

    campuses: Mapped[list["Campus"]] = relationship(back_populates="college", cascade="all, delete-orphan")


class Campus(Base):
    __tablename__ = "campuses"
    __table_args__ = (UniqueConstraint("college_id", "name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    college_id: Mapped[int] = mapped_column(ForeignKey("colleges.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(120))

    college: Mapped[College] = relationship(back_populates="campuses")
