"""News endpoints: GET /stories, GET /stories/{id}, GET /digest/today, plus small helpers for the UI."""
from datetime import date, datetime, time, timedelta, timezone

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.core.db import get_db
from app.core.security import optional_user
from app.models import CompanyFollow, JobRun, RawItem, Source, Story, StoryCompany, User
from app.schemas.story import (
    CategoryCount,
    CompanyTag,
    Digest,
    PipelineStatus,
    RankBreakdown,
    SourceLink,
    StoryDetail,
    StoryOut,
    StoryPage,
)
from app.services.categories import CATEGORIES
from app.services.personalize import pick_digest
from app.services.translate import TranslationUnavailable, translate_story
from app.services.pipeline import aware
from app.services.profile import local_today, record_open, streak_days

router = APIRouter(tags=["news"])


def _base_query():
    """Only stories that have a summary are shown to users."""
    return (select(Story).where(Story.summary.is_not(None))
            .options(selectinload(Story.items).selectinload(RawItem.source),
                     selectinload(Story.company_links).selectinload(StoryCompany.company)))


def to_out(st: Story, following: set[int] | None = None, college_id: int | None = None) -> StoryOut:
    items = st.items
    published = max((aware(i.published_at) for i in items), default=aware(st.created_at))
    return StoryOut(
        id=st.id, title=st.title, url=st.url, summary=st.summary, why_it_matters=st.why_it_matters,
        category=st.category, rank_score=round(st.rank_score, 1), source_count=len({i.source_id for i in items}),
        primary_source=items[0].source.name if items else None, published_at=published,
        created_at=aware(st.created_at),
        companies=[CompanyTag(id=l.company.id, name=l.company.name, slug=l.company.slug, signal=l.signal,
                              following=l.company_id in (following or set()))
                   for l in sorted(st.company_links, key=lambda l: (not l.in_title, l.company.name))
                   if college_id is None or l.company.college_id == college_id],
    )


@router.get("/stories", response_model=StoryPage)
def list_stories(
    category: str | None = Query(None, description=f"One of: {', '.join(CATEGORIES)}"),
    day: date | None = Query(None, alias="date", description="YYYY-MM-DD (UTC); default = last 7 days"),
    q: str | None = Query(None, max_length=100, description="Search in titles"),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    query = _base_query()
    if category:
        if category not in CATEGORIES:
            raise HTTPException(422, f"Unknown category. Use one of: {', '.join(CATEGORIES)}")
        query = query.where(Story.category == category)
    if day:
        start = datetime.combine(day, time.min, tzinfo=timezone.utc)
        query = query.where(Story.created_at >= start, Story.created_at < start + timedelta(days=1))
    else:
        query = query.where(Story.created_at >= datetime.now(timezone.utc) - timedelta(days=7))
    if q:
        query = query.where(Story.title.ilike(f"%{q}%"))
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = db.scalars(query.order_by(Story.rank_score.desc()).limit(limit).offset(offset)).all()
    return StoryPage(items=[to_out(s) for s in rows], total=total or 0, limit=limit, offset=offset)


@router.get("/stories/{story_id}", response_model=StoryDetail)
def get_story(story_id: int, db: Session = Depends(get_db)):
    st = db.scalar(_base_query().where(Story.id == story_id))
    if not st:
        raise HTTPException(404, "Story not found")
    base = to_out(st)
    return StoryDetail(
        **base.model_dump(),
        summary_model=st.summary_model,
        rank=RankBreakdown(engagement=st.engagement_score, recency=st.recency_score,
                           credibility=st.credibility_score, relevance=st.relevance_score),
        sources=[SourceLink(source=i.source.name, source_type=i.source.type, title=i.title, url=i.url,
                            discussion_url=i.discussion_url, score=i.score, comments=i.comments,
                            published_at=aware(i.published_at)) for i in st.items],
    )


def followed_ids(db: Session, user: User | None) -> set[int]:
    if not user:
        return set()
    return set(db.scalars(select(CompanyFollow.company_id).where(CompanyFollow.user_id == user.id)))


def build_digest(db: Session, user: User | None = None) -> Digest:
    """Top stories from the last DIGEST_WINDOW_HOURS, personalised by interests when we know the user.

    Tops up with older stories on quiet days so the digest is never short.
    """
    s = get_settings()
    since = datetime.now(timezone.utc) - timedelta(hours=s.digest_window_hours)
    pool = list(db.scalars(_base_query().where(Story.created_at >= since)
                           .order_by(Story.rank_score.desc()).limit(40)))
    if len(pool) < s.digest_size:
        seen = [st.id for st in pool] or [-1]
        pool += db.scalars(_base_query().where(Story.id.not_in(seen))
                           .order_by(Story.created_at.desc(), Story.rank_score.desc())
                           .limit(s.digest_size - len(pool)))
    interests = {i.category for i in user.interests} if user else set()
    following = followed_ids(db, user)
    picked = pick_digest(pool, interests, following)
    last_run = db.scalar(select(JobRun.finished_at).where(JobRun.status.in_(["ok", "partial"]))
                         .order_by(JobRun.id.desc()).limit(1))
    stories = []
    for st, match in picked:
        out = to_out(st, following)
        out.for_you = match
        stories.append(out)
    return Digest(date=local_today(), generated_at=aware(last_run) if last_run else None, stories=stories,
                  personalized=bool(interests or following))


@router.get("/digest/today", response_model=Digest)
def digest_today(user: User | None = Depends(optional_user), db: Session = Depends(get_db)):
    """Today's digest. Logged in: personalised, and counts towards your daily streak."""
    digest = build_digest(db, user)
    if user:
        record_open(db, user.id, "web")
        digest.streak = streak_days(db, user.id)[0]
    return digest


@router.get("/categories", response_model=list[CategoryCount])
def categories(db: Session = Depends(get_db)):
    since = datetime.now(timezone.utc) - timedelta(days=7)
    counts = dict(db.execute(select(Story.category, func.count()).where(
        Story.summary.is_not(None), Story.created_at >= since).group_by(Story.category)).all())
    return [CategoryCount(category=c, count=counts.get(c, 0)) for c in CATEGORIES]


@router.get("/status", response_model=PipelineStatus)
def status(db: Session = Depends(get_db)):
    since = datetime.now(timezone.utc) - timedelta(hours=24)
    last = db.scalar(select(JobRun).order_by(JobRun.id.desc()).limit(1))
    return PipelineStatus(
        last_run_at=aware(last.finished_at) if last and last.finished_at else None,
        last_status=last.status if last else None,
        stories_today=db.scalar(select(func.count(Story.id)).where(Story.created_at >= since)) or 0,
        duplicates_merged_today=db.scalar(select(func.coalesce(func.sum(JobRun.duplicates_merged), 0))
                                          .where(JobRun.started_at >= since)) or 0,
        sources_enabled=db.scalar(select(func.count(Source.id)).where(Source.enabled.is_(True))) or 0,
        ai_enabled=get_settings().llm_enabled,
    )


class TranslationResponse(BaseModel):
    story_id: int
    lang: str
    summary: str
    why_it_matters: str


@router.get("/stories/{story_id}/translate", response_model=TranslationResponse)
def translate(story_id: int, lang: Literal["te", "hi"], db: Session = Depends(get_db)):
    """Telugu (te) or Hindi (hi) version of a story's summary. Cached after the first request."""
    st = db.scalar(_base_query().where(Story.id == story_id))
    if not st:
        raise HTTPException(404, "Story not found")
    try:
        t = translate_story(db, st, lang)
    except TranslationUnavailable as exc:
        raise HTTPException(503, str(exc)) from exc
    return TranslationResponse(story_id=st.id, lang=lang, summary=t.summary, why_it_matters=t.why_it_matters)
