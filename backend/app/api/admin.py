"""Admin endpoints. Access: a logged-in admin (JWT), or the X-Admin-Token header for scripts/cron."""
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db
from app.core.security import optional_user
from app.jobs.scheduler import news_job
from app.api.auth import pilot_college
from app.models import Answer, Campus, College, Company, JobRun, Question, Report, Source, User, VerificationRequest
from app.services.companies import backfill_company, slugify
from app.services.metrics import compute_metrics
from app.services.profile import VERIFIED_ALUMNI, add_badge, badge_text

router = APIRouter(prefix="/admin", tags=["admin"])


def require_admin(x_admin_token: str | None = Header(None), user: User | None = Depends(optional_user)) -> User | None:
    if user and user.role == "admin":
        return user
    if x_admin_token and x_admin_token == get_settings().admin_token:
        return None
    raise HTTPException(403, "Admins only")


@router.post("/pipeline/run", dependencies=[Depends(require_admin)], status_code=202)
def trigger_pipeline(background: BackgroundTasks):
    """Run the news pipeline now, in the background."""
    background.add_task(news_job)
    return {"started": True}


@router.get("/pipeline/runs", dependencies=[Depends(require_admin)])
def recent_runs(db: Session = Depends(get_db)):
    runs = db.scalars(select(JobRun).order_by(JobRun.id.desc()).limit(20))
    return [{c.name: getattr(r, c.name) for c in JobRun.__table__.columns} for r in runs]


@router.get("/sources", dependencies=[Depends(require_admin)])
def list_sources(db: Session = Depends(get_db)):
    return [{"id": s.id, "name": s.name, "type": s.type, "url": s.url, "credibility": s.credibility_score,
             "enabled": s.enabled, "last_fetched_at": s.last_fetched_at, "last_error": s.last_error}
            for s in db.scalars(select(Source).order_by(Source.name))]


# --- Alumni verification queue ---

@router.get("/verifications", dependencies=[Depends(require_admin)])
def list_verifications(status: Literal["pending", "approved", "rejected"] = "pending", db: Session = Depends(get_db)):
    rows = db.scalars(select(VerificationRequest).where(VerificationRequest.status == status)
                      .order_by(VerificationRequest.created_at))
    out = []
    for r in rows:
        u = r.user
        campus = db.get(Campus, u.profile.campus_id) if u.profile and u.profile.campus_id else None
        college = db.get(College, u.college_id)
        out.append({
            "id": r.id, "method": r.method, "evidence": r.evidence, "note": r.note, "status": r.status,
            "created_at": r.created_at,
            "user": {"id": u.id, "name": u.name, "badge": badge_text(u, campus.name if campus else None, college.name if college else None),
                     "company": u.profile.company if u.profile else None,
                     "job_role": u.profile.job_role if u.profile else None},
        })
    return out


class Decision(BaseModel):
    action: Literal["approve", "reject"]


@router.post("/verifications/{request_id}")
def decide(request_id: int, body: Decision, admin: User | None = Depends(require_admin),
           db: Session = Depends(get_db)):
    r = db.get(VerificationRequest, request_id)
    if not r:
        raise HTTPException(404, "Request not found")
    if r.status != "pending":
        raise HTTPException(409, f"Already {r.status}")
    r.status = "approved" if body.action == "approve" else "rejected"
    r.reviewed_by = admin.id if admin else None
    r.reviewed_at = datetime.now(timezone.utc)
    if body.action == "approve":
        add_badge(r.user, VERIFIED_ALUMNI)
    db.commit()
    return {"id": r.id, "status": r.status}


# --- Companies ---

class CompanyIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    description: str = Field("", max_length=600)
    aliases: list[str] = Field(default_factory=list, max_length=10)


@router.post("/companies", status_code=201)
def add_company(body: CompanyIn, admin: User | None = Depends(require_admin), db: Session = Depends(get_db)):
    """Add a company page and immediately tag the last 30 days of stories that mention it."""
    college_id = pilot_college(db).id  # company pages are shared by every college
    slug = slugify(body.name)
    if db.scalar(select(Company.id).where(Company.college_id == college_id, Company.slug == slug)):
        raise HTTPException(409, f"{body.name} already has a page.")
    company = Company(college_id=college_id, name=body.name.strip(), slug=slug, description=body.description.strip(),
                      aliases=[a.strip() for a in body.aliases if a.strip()], roadmap=[])
    db.add(company)
    db.commit()
    return {"id": company.id, "slug": company.slug, "stories_matched": backfill_company(db, company)}


@router.put("/companies/{company_id}", dependencies=[Depends(require_admin)])
def edit_company(company_id: int, body: CompanyIn, db: Session = Depends(get_db)):
    company = db.get(Company, company_id)
    if not company:
        raise HTTPException(404, "Company not found")
    company.name, company.description = body.name.strip(), body.description.strip()
    company.aliases = [a.strip() for a in body.aliases if a.strip()]
    db.commit()
    return {"id": company.id, "stories_matched": backfill_company(db, company)}


# --- Moderation queue ---

@router.get("/reports", dependencies=[Depends(require_admin)])
def list_reports(db: Session = Depends(get_db)):
    """Open reports grouped by the reported post, most-reported first."""
    groups: dict[tuple[str, int], list[Report]] = {}
    for r in db.scalars(select(Report).where(Report.status == "open").order_by(Report.created_at)):
        groups.setdefault((r.target_type, r.target_id), []).append(r)
    out = []
    for (ttype, tid), reports in groups.items():
        target = db.get(Question if ttype == "question" else Answer, tid)
        if not target:
            continue
        question = target if ttype == "question" else target.question
        out.append({
            "target_type": ttype, "target_id": tid, "question_id": question.id,
            "text": (f"{target.title}\n{target.body}" if ttype == "question" else target.body)[:1500],
            "author": target.author.name, "hidden": target.hidden, "count": len(reports),
            "reasons": sorted({r.reason for r in reports}),
            "details": [r.detail for r in reports if r.detail][:5],
            "first_reported_at": reports[0].created_at,
        })
    return sorted(out, key=lambda g: -g["count"])


class Moderation(BaseModel):
    action: Literal["remove", "keep"]


@router.post("/reports/{target_type}/{target_id}", dependencies=[Depends(require_admin)])
def moderate(target_type: Literal["question", "answer"], target_id: int, body: Moderation,
             db: Session = Depends(get_db)):
    """Remove (hide for good) or keep (restore) a reported post, closing its reports."""
    target = db.get(Question if target_type == "question" else Answer, target_id)
    if not target:
        raise HTTPException(404, "Not found")
    target.hidden = body.action == "remove"
    for r in db.scalars(select(Report).where(Report.target_type == target_type, Report.target_id == target_id,
                                             Report.status == "open")):
        r.status = "removed" if body.action == "remove" else "dismissed"
    db.commit()
    return {"hidden": target.hidden}


# --- Metrics dashboard ---

@router.get("/metrics")
def metrics(days: int = Query(14, ge=7, le=90), admin: User | None = Depends(require_admin),
            db: Session = Depends(get_db)):
    """Everything on the admin metrics page: daily series and headline numbers."""
    return compute_metrics(db, None, days)
