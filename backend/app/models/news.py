"""News engine models: sources, raw fetched items, and deduplicated stories."""
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.core.types import EmbeddingType


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Source(Base):
    """A place we fetch from: a subreddit, HN, an RSS feed or GitHub."""

    __tablename__ = "sources"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    type: Mapped[str] = mapped_column(String(20))  # reddit | hn | rss | github
    url: Mapped[str] = mapped_column(String(500))  # subreddit name, feed URL, etc.
    credibility_score: Mapped[float] = mapped_column(Float, default=0.6)  # 0..1
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    last_fetched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(Text)

    items: Mapped[list["RawItem"]] = relationship(back_populates="source")


class Story(Base):
    """One real-world story; may group several RawItems from different sources."""

    __tablename__ = "stories"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(500))
    url: Mapped[str] = mapped_column(String(1000))  # primary link (best-ranked item)
    summary: Mapped[str | None] = mapped_column(Text)
    why_it_matters: Mapped[str | None] = mapped_column(Text)
    category: Mapped[str | None] = mapped_column(String(40), index=True)

    # Ranking: final score plus its parts, so the UI can explain "why is this #1".
    rank_score: Mapped[float] = mapped_column(Float, default=0.0, index=True)
    engagement_score: Mapped[float] = mapped_column(Float, default=0.0)
    recency_score: Mapped[float] = mapped_column(Float, default=0.0)
    credibility_score: Mapped[float] = mapped_column(Float, default=0.0)
    relevance_score: Mapped[float | None] = mapped_column(Float)  # LLM 0..10, cached

    summarized_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    summary_model: Mapped[str | None] = mapped_column(String(80))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    items: Mapped[list["RawItem"]] = relationship(
        secondary="story_items", back_populates="stories", order_by="RawItem.score.desc()"
    )
    company_links: Mapped[list["StoryCompany"]] = relationship(viewonly=True)  # noqa: F821


class RawItem(Base):
    """A single fetched link. We keep only metadata + a short excerpt, never full article text."""

    __tablename__ = "raw_items"
    # The same link may be posted on several sources; each (source, url) pair is stored once.
    __table_args__ = (UniqueConstraint("source_id", "normalized_url"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id", ondelete="CASCADE"), index=True)
    external_id: Mapped[str | None] = mapped_column(String(200))
    title: Mapped[str] = mapped_column(String(500))
    url: Mapped[str] = mapped_column(String(1000))
    normalized_url: Mapped[str] = mapped_column(String(1000), index=True)
    discussion_url: Mapped[str | None] = mapped_column(String(1000))  # HN / Reddit comments page
    excerpt: Mapped[str | None] = mapped_column(Text)  # capped at ~500 chars
    score: Mapped[int] = mapped_column(Integer, default=0)
    comments: Mapped[int] = mapped_column(Integer, default=0)
    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    embedding: Mapped[list[float] | None] = mapped_column(EmbeddingType)
    embedding_model: Mapped[str | None] = mapped_column(String(60))

    source: Mapped[Source] = relationship(back_populates="items")
    stories: Mapped[list[Story]] = relationship(secondary="story_items", back_populates="items")


class StoryItem(Base):
    __tablename__ = "story_items"

    story_id: Mapped[int] = mapped_column(ForeignKey("stories.id", ondelete="CASCADE"), primary_key=True)
    raw_item_id: Mapped[int] = mapped_column(
        ForeignKey("raw_items.id", ondelete="CASCADE"), primary_key=True, unique=True
    )


class TelegramSubscriber(Base):
    """Phase 1 stand-in for User.telegram_chat_id; merged into users in Phase 2."""

    __tablename__ = "telegram_subscribers"

    id: Mapped[int] = mapped_column(primary_key=True)
    chat_id: Mapped[str] = mapped_column(String(64), unique=True)
    username: Mapped[str | None] = mapped_column(String(120))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class JobRun(Base):
    """Audit log for every scheduled pipeline run (feeds the metrics dashboard later)."""

    __tablename__ = "job_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    job: Mapped[str] = mapped_column(String(60))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(20), default="running")  # running|ok|partial|failed
    items_fetched: Mapped[int] = mapped_column(Integer, default=0)
    items_new: Mapped[int] = mapped_column(Integer, default=0)
    duplicates_merged: Mapped[int] = mapped_column(Integer, default=0)
    stories_summarized: Mapped[int] = mapped_column(Integer, default=0)
    summary_seconds: Mapped[float] = mapped_column(Float, default=0.0)
    errors: Mapped[str | None] = mapped_column(Text)


class StoryTranslation(Base):
    """Cached Telugu/Hindi versions of a story's summary (generated once, on request)."""

    __tablename__ = "story_translations"

    story_id: Mapped[int] = mapped_column(ForeignKey("stories.id", ondelete="CASCADE"), primary_key=True)
    lang: Mapped[str] = mapped_column(String(5), primary_key=True)  # te | hi
    summary: Mapped[str] = mapped_column(Text)
    why_it_matters: Mapped[str] = mapped_column(Text)
    model: Mapped[str] = mapped_column(String(80))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
