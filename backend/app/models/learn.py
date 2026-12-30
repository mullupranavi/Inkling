"""Learn mode: per-story learn cards and the weekly quiz."""
from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models.news import utcnow


class LearnCard(Base):
    """One row per (story, level). Resource/task/interview points are shared across levels."""

    __tablename__ = "learn_cards"
    __table_args__ = (UniqueConstraint("story_id", "level"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    story_id: Mapped[int] = mapped_column(ForeignKey("stories.id", ondelete="CASCADE"), index=True)
    level: Mapped[str] = mapped_column(String(12))  # beginner | intermediate | advanced
    concept: Mapped[str] = mapped_column(String(120))
    explanation: Mapped[str] = mapped_column(Text)
    resource_title: Mapped[str] = mapped_column(String(200))
    resource_url: Mapped[str] = mapped_column(String(600))
    resource_type: Mapped[str] = mapped_column(String(20))  # docs | video | article | course
    task: Mapped[str] = mapped_column(Text)
    task_minutes: Mapped[int] = mapped_column(Integer, default=10)
    interview_points: Mapped[list] = mapped_column(JSON)
    model: Mapped[str] = mapped_column(String(80))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Quiz(Base):
    __tablename__ = "quizzes"

    id: Mapped[int] = mapped_column(primary_key=True)
    week: Mapped[str] = mapped_column(String(10), unique=True)  # ISO week, e.g. 2026-W50
    questions_json: Mapped[list] = mapped_column(JSON)  # [{q, options[4], answer, explanation, story_id}]
    model: Mapped[str] = mapped_column(String(80))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class QuizAttempt(Base):
    __tablename__ = "quiz_attempts"
    __table_args__ = (UniqueConstraint("user_id", "quiz_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    quiz_id: Mapped[int] = mapped_column(ForeignKey("quizzes.id", ondelete="CASCADE"), index=True)
    answers: Mapped[list] = mapped_column(JSON)
    score: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
