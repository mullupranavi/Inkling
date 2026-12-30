"""Response models for the news API."""
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict


class SourceLink(BaseModel):
    """One original source for a story (we always link out, never republish)."""

    model_config = ConfigDict(from_attributes=True)

    source: str
    source_type: str
    title: str
    url: str
    discussion_url: str | None
    score: int
    comments: int
    published_at: datetime


class RankBreakdown(BaseModel):
    engagement: float
    recency: float
    credibility: float
    relevance: float | None


class CompanyTag(BaseModel):
    id: int
    name: str
    slug: str
    signal: str  # news | hiring | internship | layoff
    following: bool = False


class StoryOut(BaseModel):
    id: int
    title: str
    url: str
    summary: str | None
    why_it_matters: str | None
    category: str | None
    rank_score: float
    source_count: int
    primary_source: str | None
    published_at: datetime
    created_at: datetime
    for_you: bool = False  # matches the user's interests or a company they follow
    companies: list[CompanyTag] = []


class StoryDetail(StoryOut):
    rank: RankBreakdown
    sources: list[SourceLink]
    summary_model: str | None


class StoryPage(BaseModel):
    items: list[StoryOut]
    total: int
    limit: int
    offset: int


class Digest(BaseModel):
    date: date
    generated_at: datetime | None
    stories: list[StoryOut]
    personalized: bool = False
    streak: int | None = None  # only for logged-in users


class CategoryCount(BaseModel):
    category: str
    count: int


class PipelineStatus(BaseModel):
    last_run_at: datetime | None
    last_status: str | None
    stories_today: int
    duplicates_merged_today: int
    sources_enabled: int
    ai_enabled: bool = False  # Telugu/Hindi summaries and AI-written cards need an AI key
