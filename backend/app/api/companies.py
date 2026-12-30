"""Company radar: GET /companies, GET /companies/{id or slug}, follow/unfollow, roadmap editing."""
from collections import Counter
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.auth import pilot_college
from app.api.stories import _base_query, followed_ids, to_out
from app.core.db import get_db
from app.core.security import current_user, optional_user
from app.models import (Campus, College, Company, CompanyFollow, RawItem, RoadmapRevision, Story, StoryCompany, StoryItem,
                        User)
from app.schemas.story import StoryOut
from app.services.pipeline import aware
from app.services.profile import VERIFIED_ALUMNI, badge_text, has_badge

router = APIRouter(tags=["companies"])
WINDOW_DAYS = 30


# --- Schemas --------------------------------------------------------------------------------

class Stage(BaseModel):
    title: str = Field(min_length=2, max_length=120)
    detail: str = Field(min_length=2, max_length=2000)

    @field_validator("title", "detail")
    @classmethod
    def _strip(cls, v: str) -> str:
        return v.strip()


class CompanySummary(BaseModel):
    id: int
    slug: str
    name: str
    description: str
    followers: int
    news_30d: int
    latest_signal: str | None  # hiring | internship | layoff, most recent in the window
    latest_signal_at: datetime | None
    has_roadmap: bool
    following: bool


class Author(BaseModel):
    name: str
    badge: str | None


class CompanyDetail(CompanySummary):
    signal_counts: dict[str, int]  # last 30 days
    roadmap: list[Stage]
    roadmap_updated_at: datetime | None
    roadmap_author: Author | None
    can_edit_roadmap: bool
    stories: list[StoryOut]


class RoadmapIn(BaseModel):
    stages: list[Stage] = Field(min_length=1, max_length=12)
    note: str | None = Field(None, max_length=300)


# --- Helpers --------------------------------------------------------------------------------

def college_id_for(db: Session, user: User | None = None) -> int:
    """Company pages are shared by students of every college (they live under the base college)."""
    return pilot_college(db).id


def find_company(db: Session, key: str, college_id: int) -> Company:
    q = select(Company).where(Company.college_id == college_id)
    company = db.scalar(q.where(Company.id == int(key)) if key.isdigit() else q.where(Company.slug == key.lower()))
    if not company:
        raise HTTPException(404, "Company not found")
    return company


def can_edit(user: User | None, company: Company) -> bool:
    """Admins, and verified alumni (from any college) who list this company on their profile, may edit."""
    if not user:
        return False
    if user.role == "admin":
        return True
    p = user.profile
    if not (has_badge(user, VERIFIED_ALUMNI) and p and p.type == "alumni" and p.company):
        return False
    names = {company.name.lower(), *(a.lower() for a in company.aliases or [])}
    return p.company.strip().lower() in names


def _summaries(db: Session, companies: list[Company], user: User | None) -> list[CompanySummary]:
    ids = [c.id for c in companies]
    since = datetime.now(timezone.utc) - timedelta(days=WINDOW_DAYS)
    followers = dict(db.execute(select(CompanyFollow.company_id, func.count()).where(
        CompanyFollow.company_id.in_(ids)).group_by(CompanyFollow.company_id)).all())
    rows = db.execute(
        select(StoryCompany.company_id, StoryCompany.signal, Story.id)
        .join(Story, Story.id == StoryCompany.story_id)
        .where(StoryCompany.company_id.in_(ids), Story.created_at >= since, Story.summary.is_not(None))
    ).all()
    # When did each story actually happen? (newest item across its sources)
    published = dict(db.execute(
        select(StoryItem.story_id, func.max(RawItem.published_at))
        .join(RawItem, RawItem.id == StoryItem.raw_item_id)
        .where(StoryItem.story_id.in_({r[2] for r in rows} or {-1})).group_by(StoryItem.story_id)
    ).all())
    news: Counter = Counter()
    latest: dict[int, tuple[str, datetime]] = {}
    for cid, signal, sid in rows:
        news[cid] += 1
        when = aware(published[sid]) if sid in published else since
        if signal != "news" and (cid not in latest or when > latest[cid][1]):
            latest[cid] = (signal, when)
    mine = followed_ids(db, user)
    return [CompanySummary(
        id=c.id, slug=c.slug, name=c.name, description=c.description, followers=followers.get(c.id, 0),
        news_30d=news[c.id], latest_signal=latest.get(c.id, (None, None))[0],
        latest_signal_at=latest.get(c.id, (None, None))[1], has_roadmap=bool(c.roadmap), following=c.id in mine,
    ) for c in companies]


# --- Endpoints ------------------------------------------------------------------------------

@router.get("/companies", response_model=list[CompanySummary])
def list_companies(q: str | None = Query(None, max_length=60), user: User | None = Depends(optional_user),
                   db: Session = Depends(get_db)):
    query = select(Company).where(Company.college_id == college_id_for(db, user))
    if q:
        query = query.where(Company.name.ilike(f"%{q.strip()}%"))
    companies = list(db.scalars(query.order_by(Company.name)))
    out = _summaries(db, companies, user)
    # Followed first, then the busiest, then A-Z.
    return sorted(out, key=lambda c: (not c.following, -c.news_30d, c.name.lower()))


@router.get("/companies/{key}", response_model=CompanyDetail)
def get_company(key: str, user: User | None = Depends(optional_user), db: Session = Depends(get_db)):
    company = find_company(db, key, college_id_for(db, user))
    summary = _summaries(db, [company], user)[0]
    since = datetime.now(timezone.utc) - timedelta(days=WINDOW_DAYS)
    stories = list(db.scalars(
        _base_query().join(StoryCompany, StoryCompany.story_id == Story.id)
        .where(StoryCompany.company_id == company.id).order_by(Story.created_at.desc()).limit(30)
    ))
    counts = Counter(l.signal for st in stories if aware(st.created_at) >= since
                     for l in st.company_links if l.company_id == company.id)
    author = None
    if company.roadmap_updated_by:
        a = db.get(User, company.roadmap_updated_by)
        if a:
            campus = db.get(Campus, a.profile.campus_id) if a.profile and a.profile.campus_id else None
            college = db.get(College, a.college_id)
            author = Author(name=a.name, badge=badge_text(a, campus.name if campus else None, college.name if college else None))
    following = followed_ids(db, user)
    return CompanyDetail(
        **summary.model_dump(),
        signal_counts={k: counts.get(k, 0) for k in ("hiring", "internship", "layoff", "news")},
        roadmap=[Stage(**s) for s in company.roadmap or []],
        roadmap_updated_at=aware(company.roadmap_updated_at) if company.roadmap_updated_at else None,
        roadmap_author=author, can_edit_roadmap=can_edit(user, company),
        stories=sorted((to_out(st, following) for st in stories),
                       key=lambda s: s.published_at, reverse=True),
    )


@router.post("/companies/{company_id}/follow")
def follow(company_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    company = find_company(db, str(company_id), college_id_for(db))
    if not db.get(CompanyFollow, (user.id, company.id)):
        db.add(CompanyFollow(user_id=user.id, company_id=company.id))
        db.commit()
    return {"following": True}


@router.delete("/companies/{company_id}/follow")
def unfollow(company_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    row = db.get(CompanyFollow, (user.id, company_id))
    if row:
        db.delete(row)
        db.commit()
    return {"following": False}


@router.put("/companies/{company_id}/roadmap")
def save_roadmap(company_id: int, body: RoadmapIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    company = find_company(db, str(company_id), college_id_for(db))
    if not can_edit(user, company):
        raise HTTPException(403, f"Only admins and verified alumni who work at {company.name} can edit this roadmap.")
    stages = [s.model_dump() for s in body.stages]
    company.roadmap = stages
    company.roadmap_updated_at = datetime.now(timezone.utc)
    company.roadmap_updated_by = user.id
    db.add(RoadmapRevision(company_id=company.id, author_id=user.id, roadmap=stages, note=body.note))
    db.commit()
    return {"saved": True, "stages": len(stages)}


@router.get("/companies/{company_id}/roadmap/revisions")
def roadmap_revisions(company_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    company = find_company(db, str(company_id), college_id_for(db))
    if not can_edit(user, company):
        raise HTTPException(403, "Only roadmap editors can see the history.")
    revs = db.scalars(select(RoadmapRevision).where(RoadmapRevision.company_id == company.id)
                      .order_by(RoadmapRevision.id.desc()).limit(50))
    names = dict(db.execute(select(User.id, User.name)).all())
    return [{"id": r.id, "author": names.get(r.author_id), "note": r.note, "stages": len(r.roadmap),
             "created_at": r.created_at} for r in revs]
