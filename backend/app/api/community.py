"""Ask Community API.

POST /questions/similar   check before posting
POST /questions/rewrite   AI rewrite of a vague question (user confirms or edits)
POST /questions           post with target filters (notifies only matching users)
GET  /questions           feed / knowledge base, with filters
GET  /questions/{id}      question with answers
POST /questions/{id}/answers
POST /answers/{id}/helpful
GET  /inbox               questions I can answer + answers to my questions
POST /community/search    AI search over stored answers only, with citations
POST /reports             report a question or answer
"""
from datetime import datetime, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db
from app.core.security import current_user, optional_user
from app.models import Answer, Campus, Company, HelpfulVote, Notification, Question, Report, SearchLog, User
from app.services.community import (
    TOPICS,
    WHO,
    YEARS,
    answer_text,
    author_label,
    award_badges,
    can_answer,
    compose_answer,
    describe_target,
    embed_one,
    find_similar,
    notify_matching_users,
    question_text,
    retrieve_answers,
    rewrite_question,
    voted_ids,
)
from app.services.pipeline import aware

router = APIRouter(tags=["community"])

Who = Literal["anyone", "peers", "seniors", "alumni"]
Year = Literal["1", "2", "3", "4", "graduated"]
Topic = Literal["courses", "clubs", "hackathons", "projects", "internships", "placements", "higher_studies", "gate",
                "other"]


# --- Schemas ----------------------------------------------------------------------------------

class Person(BaseModel):
    id: int
    name: str
    badge: str | None
    type: str | None
    badges: list[str] = []


class CollegeRef(BaseModel):
    id: int
    name: str


class CompanyRef(BaseModel):
    id: int
    name: str
    slug: str


class QuestionOut(BaseModel):
    id: int
    title: str
    body: str
    topic: str
    topic_label: str
    company: CompanyRef | None
    target_who: str
    target_year: str | None
    target_branch: str | None
    target_campus_id: int | None
    target_college_only: bool
    target_text: str
    college: CollegeRef | None  # the asker's college
    author: Person
    status: str
    answer_count: int
    answered_by_alumni: int
    answered_by_students: int
    created_at: datetime
    can_answer: bool = False
    mine: bool = False


class AnswerOut(BaseModel):
    id: int
    body: str
    helpful_votes: int
    voted: bool
    mine: bool
    author: Person
    via: str
    created_at: datetime


class QuestionDetail(QuestionOut):
    answers: list[AnswerOut]
    similar: list[QuestionOut]
    hidden: bool = False


class QuestionPage(BaseModel):
    items: list[QuestionOut]
    total: int


class SimilarIn(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    body: str = Field("", max_length=4000)


class SimilarHit(BaseModel):
    question: QuestionOut
    similarity: float
    top_answer: AnswerOut | None


class RewriteIn(SimilarIn):
    topic: Topic = "other"
    company_id: int | None = None


class RewriteOut(BaseModel):
    title: str
    body: str
    changed: bool
    model: str


class QuestionIn(BaseModel):
    title: str = Field(min_length=10, max_length=200)
    body: str = Field("", max_length=4000)
    topic: Topic
    company_id: int | None = None
    target_who: Who = "anyone"
    target_year: Year | None = None
    target_branch: str | None = Field(None, max_length=60)
    target_campus_id: int | None = None
    target_college_only: bool = False  # True: only people from the asker's college are asked

    @field_validator("title")
    @classmethod
    def _title(cls, v: str) -> str:
        v = " ".join(v.split())
        return v if v.endswith("?") or len(v) > 60 else v + "?"


class AnswerIn(BaseModel):
    body: str = Field(min_length=20, max_length=6000)


class SearchIn(BaseModel):
    query: str = Field(min_length=3, max_length=300)
    college_id: int | None = None  # only answers to questions from this college
    answered_by: Literal["alumni", "students"] | None = None
    company_id: int | None = None
    topic: Topic | None = None
    branch: str | None = None
    campus_id: int | None = None
    answerer_year: int | None = Field(None, ge=1, le=5)


class Citation(BaseModel):
    n: int
    answer_id: int
    question_id: int
    question_title: str
    excerpt: str
    author: str
    helpful_votes: int


class SearchOut(BaseModel):
    found: bool
    answer: str | None
    citations: list[Citation]
    model: str
    message: str | None = None


class ReportIn(BaseModel):
    target_type: Literal["question", "answer"]
    target_id: int
    reason: Literal["nda", "spam", "abusive", "wrong", "other"]
    detail: str | None = Field(None, max_length=500)


# --- Helpers ------------------------------------------------------------------------------------

def person(db: Session, u: User) -> Person:
    return Person(id=u.id, name=u.name, badge=author_label(db, u) if u.profile else None,
                  type=u.profile.type if u.profile else None, badges=(u.profile.badges or []) if u.profile else [])


def q_out(db: Session, q: Question, viewer: User | None) -> QuestionOut:
    visible = [a for a in q.answers if not a.hidden]
    alumni = sum(1 for a in visible if a.author.profile and a.author.profile.type == "alumni")
    return QuestionOut(
        id=q.id, title=q.title, body=q.body, topic=q.topic, topic_label=TOPICS.get(q.topic, q.topic),
        company=CompanyRef(id=q.company.id, name=q.company.name, slug=q.company.slug) if q.company else None,
        target_who=q.target_who, target_year=q.target_year, target_branch=q.target_branch,
        target_campus_id=q.target_campus_id, target_college_only=q.target_college_only,
        target_text=describe_target(db, q), college=CollegeRef(id=q.college.id, name=q.college.name) if q.college else None,
        author=person(db, q.author),
        status=q.status, answer_count=len(visible), answered_by_alumni=alumni,
        answered_by_students=len(visible) - alumni, created_at=aware(q.created_at),
        can_answer=bool(viewer and can_answer(viewer, q)), mine=bool(viewer and viewer.id == q.author_id),
    )


def a_out(db: Session, a: Answer, viewer: User | None, voted: set[int]) -> AnswerOut:
    return AnswerOut(id=a.id, body=a.body, helpful_votes=a.helpful_votes, voted=a.id in voted,
                     mine=bool(viewer and viewer.id == a.author_id), author=person(db, a.author), via=a.via,
                     created_at=aware(a.created_at))


def visible_question(db: Session, qid: int, viewer: User | None) -> Question:
    q = db.get(Question, qid)
    if not q or (q.hidden and not (viewer and (viewer.role == "admin" or viewer.id == q.author_id))):
        raise HTTPException(404, "Question not found")
    return q


def require_verified(user: User) -> None:
    if not user.verified:
        msg = ("Verify your alumni status on your profile first."
               if user.profile and user.profile.type == "alumni" else "Confirm your email first.")
        raise HTTPException(403, msg)


def create_answer(db: Session, user: User, q: Question, body: str, via: str = "web") -> Answer:
    """Shared by the web and the Telegram bot."""
    require_verified(user)
    if q.status == "closed" or q.hidden:
        raise HTTPException(409, "This question is closed to new answers.")
    if q.author_id == user.id:
        raise HTTPException(400, "You can't answer your own question. Add details by editing it instead.")
    model, vec = embed_one(answer_text(q.title, body))
    a = Answer(question_id=q.id, author_id=user.id, body=body.strip(), embedding=vec, embedding_model=model, via=via)
    db.add(a)
    q.status = "answered"
    db.flush()
    db.add(Notification(user_id=q.author_id, kind="answer", question_id=q.id, answer_id=a.id))
    award_badges(db, user)
    db.commit()
    return a


# --- Asking ---------------------------------------------------------------------------------------

@router.post("/questions/similar", response_model=list[SimilarHit])
def similar(body: SimilarIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    hits = []
    for q, sim in find_similar(db, None, body.title, body.body):
        answers = sorted([a for a in q.answers if not a.hidden], key=lambda a: (-a.helpful_votes, a.created_at))
        top = a_out(db, answers[0], user, voted_ids(db, user, [answers[0].id])) if answers else None
        hits.append(SimilarHit(question=q_out(db, q, user), similarity=round(sim, 3), top_answer=top))
    return hits


@router.post("/questions/rewrite", response_model=RewriteOut)
def rewrite(body: RewriteIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    company = db.get(Company, body.company_id) if body.company_id else None
    out, model = rewrite_question(user, body.title, body.body, body.topic, company.name if company else None)
    return RewriteOut(title=out.title, body=out.body, changed=out.changed, model=model)


@router.post("/questions", response_model=QuestionDetail, status_code=201)
def ask(body: QuestionIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    require_verified(user)
    p = user.profile
    if body.target_who in ("peers", "seniors") and (not p or p.type != "student"):
        raise HTTPException(422, "Peers and seniors only make sense for current students. Choose Anyone or Alumni.")
    if body.target_who == "alumni" and body.target_year and body.target_year != "graduated":
        raise HTTPException(422, "Alumni have graduated; pick 'Graduated' or no year.")
    if body.company_id and not db.get(Company, body.company_id):
        raise HTTPException(422, "Unknown company.")
    if body.target_campus_id and not db.scalar(select(Campus.id).where(Campus.id == body.target_campus_id,
                                                                       Campus.college_id == user.college_id)):
        raise HTTPException(422, "Unknown campus.")
    model, vec = embed_one(question_text(body.title, body.body))
    q = Question(author_id=user.id, college_id=user.college_id, title=body.title, body=body.body.strip(),
                 topic=body.topic, company_id=body.company_id, target_who=body.target_who,
                 target_year=body.target_year, target_branch=body.target_branch,
                 target_campus_id=body.target_campus_id, target_college_only=body.target_college_only, author_year=p.year if p and p.type == "student" else None,
                 embedding=vec, embedding_model=model)
    db.add(q)
    db.commit()
    notify_matching_users(db, q)
    return get_question(q.id, user, db)


# --- Reading ---------------------------------------------------------------------------------------

@router.get("/questions", response_model=QuestionPage)
def list_questions(
    who: Who | None = None,
    year: Year | None = None,
    branch: str | None = None,
    campus: int | None = None,
    topic: Topic | None = None,
    company: str | None = Query(None, description="company id or slug"),
    college: int | None = Query(None, description="only questions asked by students/alumni of this college"),
    status: Literal["open", "answered"] | None = None,
    answered_by: Literal["alumni", "students"] | None = None,
    q: str | None = Query(None, max_length=100),
    mine: bool = False,
    limit: int = Query(20, ge=1, le=50),
    offset: int = Query(0, ge=0),
    user: User | None = Depends(optional_user),
    db: Session = Depends(get_db),
):
    query = select(Question).where(Question.hidden.is_(False))  # every college's questions
    if college:
        query = query.where(Question.college_id == college)
    if who and who != "anyone":
        query = query.where(Question.target_who == who)
    if year:
        query = query.where(Question.target_year == year)
    if branch:
        query = query.where(Question.target_branch == branch)
    if campus:
        query = query.where(Question.target_campus_id == campus)
    if topic:
        query = query.where(Question.topic == topic)
    if company:
        cid = int(company) if company.isdigit() else db.scalar(select(Company.id).where(Company.slug == company.lower()))
        query = query.where(Question.company_id == (cid or -1))
    if status:
        query = query.where(Question.status == status)
    if q:
        like = f"%{q.strip()}%"
        query = query.where(or_(Question.title.ilike(like), Question.body.ilike(like)))
    if mine:
        if not user:
            raise HTTPException(401, "Log in to see your questions")
        query = query.where(Question.author_id == user.id)
    rows = list(db.scalars(query.order_by(Question.created_at.desc())))
    if answered_by:  # filter on who answered ("answers from alumni about Zscaler")
        want_alumni = answered_by == "alumni"
        rows = [r for r in rows if any(not a.hidden and a.author.profile and
                                       (a.author.profile.type == "alumni") == want_alumni for a in r.answers)]
    page = rows[offset:offset + limit]
    return QuestionPage(items=[q_out(db, r, user) for r in page], total=len(rows))


@router.get("/questions/{qid}", response_model=QuestionDetail)
def get_question(qid: int, user: User | None = Depends(optional_user), db: Session = Depends(get_db)):
    q = visible_question(db, qid, user)
    answers = sorted([a for a in q.answers if not a.hidden or (user and user.role == "admin")],
                     key=lambda a: (-a.helpful_votes, a.created_at))
    voted = voted_ids(db, user, [a.id for a in answers])
    if user:  # opening a question clears its inbox items
        for n in db.scalars(select(Notification).where(Notification.user_id == user.id,
                                                       Notification.question_id == q.id, Notification.seen.is_(False))):
            n.seen = True
        db.commit()
    return QuestionDetail(
        **q_out(db, q, user).model_dump(),
        answers=[a_out(db, a, user, voted) for a in answers],
        similar=[q_out(db, s, user) for s, _ in find_similar(db, None, q.title, q.body, 3, exclude_id=q.id)],
        hidden=q.hidden,
    )


# --- Answering & voting ------------------------------------------------------------------------------

@router.post("/questions/{qid}/answers", response_model=AnswerOut, status_code=201)
def answer(qid: int, body: AnswerIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    q = visible_question(db, qid, user)
    a = create_answer(db, user, q, body.body)
    return a_out(db, a, user, set())


@router.post("/answers/{aid}/helpful")
def helpful(aid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Toggle a helpful vote."""
    a = db.get(Answer, aid)
    if not a or a.hidden:
        raise HTTPException(404, "Answer not found")
    if a.author_id == user.id:
        raise HTTPException(400, "You can't vote for your own answer.")
    vote = db.get(HelpfulVote, (user.id, aid))
    if vote:
        db.delete(vote)
        a.helpful_votes = max(0, a.helpful_votes - 1)
    else:
        db.add(HelpfulVote(user_id=user.id, answer_id=aid))
        a.helpful_votes += 1
    award_badges(db, a.author)
    db.commit()
    return {"helpful_votes": a.helpful_votes, "voted": vote is None}


# --- Inbox --------------------------------------------------------------------------------------------

class InboxAnswer(BaseModel):
    question_id: int
    question_title: str
    answer_id: int
    author: Person
    excerpt: str
    created_at: datetime
    seen: bool


class InboxOut(BaseModel):
    to_answer: list[QuestionOut]
    answers_to_mine: list[InboxAnswer]
    unseen: int


@router.get("/inbox", response_model=InboxOut)
def inbox(user: User = Depends(current_user), db: Session = Depends(get_db)):
    since = datetime.now(timezone.utc) - timedelta(days=60)
    answered = set(db.scalars(select(Answer.question_id).where(Answer.author_id == user.id)))
    candidates = db.scalars(select(Question).where(
        Question.hidden.is_(False), Question.status != "closed",
        Question.created_at >= since).order_by(Question.status.desc(), Question.created_at.desc()).limit(300))
    # "open" sorts after "answered" alphabetically, so desc puts unanswered first.
    to_answer = [q_out(db, q, user) for q in candidates if q.id not in answered and can_answer(user, q)][:30]
    notes = list(db.scalars(select(Notification).where(Notification.user_id == user.id, Notification.kind == "answer")
                            .order_by(Notification.created_at.desc()).limit(30)))
    answers_to_mine = []
    for n in notes:
        a = db.get(Answer, n.answer_id) if n.answer_id else None
        if a and not a.hidden:
            answers_to_mine.append(InboxAnswer(question_id=a.question_id, question_title=a.question.title,
                                               answer_id=a.id, author=person(db, a.author), excerpt=a.body[:220],
                                               created_at=aware(a.created_at), seen=n.seen))
    return InboxOut(to_answer=to_answer, answers_to_mine=answers_to_mine, unseen=unseen_count(db, user))


def unseen_count(db: Session, user: User) -> int:
    return db.scalar(select(func.count(Notification.id)).where(Notification.user_id == user.id,
                                                               Notification.seen.is_(False))) or 0


@router.get("/inbox/count")
def inbox_count(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return {"unseen": unseen_count(db, user)}


# --- Knowledge-base search ----------------------------------------------------------------------------

@router.post("/community/search", response_model=SearchOut)
def search(body: SearchIn, user: User | None = Depends(optional_user), db: Session = Depends(get_db)):
    hits = retrieve_answers(db, body.college_id, body.query, answered_by=body.answered_by, company_id=body.company_id,
                            topic=body.topic, branch=body.branch, campus_id=body.campus_id,
                            answerer_year=body.answerer_year)
    text, cited, model = compose_answer(db, body.query, hits)
    db.add(SearchLog(user_id=user.id if user else None, found=bool(text), citations=len(cited)))
    db.commit()
    if not text:
        return SearchOut(found=False, answer=None, citations=[], model=model,
                         message="No one has answered this yet.")
    citations = [Citation(n=n, answer_id=a.id, question_id=a.question_id, question_title=a.question.title,
                          excerpt=a.body[:280], author=author_label(db, a.author), helpful_votes=a.helpful_votes)
                 for n, (a, _) in enumerate(hits, start=1) if n in cited]
    return SearchOut(found=True, answer=text, citations=citations, model=model)


# --- Moderation -----------------------------------------------------------------------------------------

@router.post("/reports", status_code=201)
def report(body: ReportIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    target = db.get(Question if body.target_type == "question" else Answer, body.target_id)
    if not target:
        raise HTTPException(404, "Not found")
    exists = db.scalar(select(Report.id).where(Report.target_type == body.target_type,
                                               Report.target_id == body.target_id, Report.reporter_id == user.id))
    if exists:
        return {"reported": True, "hidden": target.hidden}
    db.add(Report(target_type=body.target_type, target_id=body.target_id, reporter_id=user.id, reason=body.reason,
                  detail=body.detail))
    db.flush()
    open_reports = db.scalar(select(func.count(Report.id)).where(
        Report.target_type == body.target_type, Report.target_id == body.target_id, Report.status == "open")) or 0
    # NDA leaks are hidden on the first report; anything else after several reports.
    if body.reason == "nda" or open_reports >= get_settings().auto_hide_reports:
        target.hidden = True
    db.commit()
    return {"reported": True, "hidden": target.hidden}


# Re-exported for templates/UI
OPTIONS = {"topics": TOPICS, "who": WHO, "years": YEARS}


@router.get("/community/options")
def community_options():
    return OPTIONS
