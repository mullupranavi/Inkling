"""Ask Community logic: who a question targets, similar-question search, AI rewrite,
badges, and the knowledge-base search (RAG) that answers only from stored community answers.
"""
import json
import logging
import re

from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import Answer, Campus, College, Company, HelpfulVote, Notification, Question, User
from app.services.embeddings import HASH_MODEL, cosine, embed_texts
from app.services.llm import LLMError, complete_json, render_prompt
from app.services.profile import badge_text, college_label, ordinal

log = logging.getLogger(__name__)

TOPICS: dict[str, str] = {
    "courses": "Courses & electives",
    "clubs": "Clubs & events",
    "hackathons": "Hackathons",
    "projects": "Projects",
    "internships": "Internships",
    "placements": "Placements",
    "higher_studies": "Higher studies",
    "gate": "GATE",
    "other": "Other",
}
WHO = {"anyone": "Anyone", "peers": "Same-year peers", "seniors": "Seniors", "alumni": "Alumni"}
YEARS = {"1": "1st years", "2": "2nd years", "3": "3rd years", "4": "4th years", "graduated": "Graduates"}


# --- Routing: who can (and should) answer a question -------------------------------------------

def can_answer(user: User, q: Question) -> bool:
    """True if `user` matches every target filter on `q` (and isn't the asker)."""
    p = user.profile
    if not (user.verified and p and user.id != q.author_id):
        return False
    if q.target_college_only and user.college_id != q.college_id:
        return False
    is_student = p.type == "student"
    if q.target_who == "alumni" and is_student:
        return False
    if q.target_who in ("peers", "seniors"):
        if not is_student or not p.year:
            return False
        if q.author_year and q.target_who == "peers" and p.year != q.author_year:
            return False
        if q.target_who == "seniors" and p.year <= (q.author_year or 0):
            return False
    if q.target_year:
        if q.target_year == "graduated" and is_student:
            return False
        if q.target_year != "graduated" and (not is_student or str(p.year) != q.target_year):
            return False
    if q.target_branch and p.branch != q.target_branch:
        return False
    if q.target_campus_id and p.campus_id != q.target_campus_id:
        return False
    return True


def describe_target(db: Session, q: Question) -> str:
    """Plain-English audience, e.g. "Seniors in CSE at Amaravati"."""
    who = WHO[q.target_who] if q.target_who != "anyone" else (YEARS[q.target_year] if q.target_year else "Anyone")
    if q.target_who != "anyone" and q.target_year:
        who += f" ({YEARS[q.target_year].lower()})"
    parts = [who]
    if q.target_branch:
        parts.append(f"in {q.target_branch}")
    if q.target_campus_id:
        campus = db.get(Campus, q.target_campus_id)
        if campus:
            parts.append(f"at {campus.name}")
    if q.target_college_only and q.college:
        parts.append(f"from {q.college.name}")
    return " ".join(parts)


def notify_matching_users(db: Session, q: Question) -> int:
    """Create inbox notifications for every verified user the question targets, from any college.

    Simple implementation (filters in Python over all users). At larger scale, push the same
    predicate into SQL or a job queue.
    """
    users = db.scalars(select(User).where(User.verified.is_(True)))
    count = 0
    for u in users:
        if can_answer(u, q):
            db.add(Notification(user_id=u.id, kind="question", question_id=q.id))
            count += 1
    db.commit()
    return count


# --- Embeddings & similar questions --------------------------------------------------------------

def question_text(title: str, body: str | None) -> str:
    return f"{title}. {title}. {(body or '')[:400]}"


def embed_one(text: str) -> tuple[str, list[float]]:
    model, vecs = embed_texts([text])
    return model, vecs[0]


def similar_threshold(model: str) -> float:
    s = get_settings()
    return s.similar_threshold_hash if model == HASH_MODEL else s.similar_threshold


def find_similar(db: Session, college_id: int | None, title: str, body: str = "", limit: int = 5,
                 exclude_id: int | None = None) -> list[tuple[Question, float]]:
    """Similar questions from every college (or one, if college_id is given)."""
    model, vec = embed_one(question_text(title, body))
    q = select(Question).where(Question.hidden.is_(False), Question.embedding_model == model)
    rows = db.scalars(q if college_id is None else q.where(Question.college_id == college_id))
    scored = [(q, cosine(vec, q.embedding)) for q in rows if q.embedding and q.id != exclude_id]
    keep = [(q, s) for q, s in scored if s >= similar_threshold(model)]
    return sorted(keep, key=lambda t: t[1], reverse=True)[:limit]


# --- AI rewrite ------------------------------------------------------------------------------------

class Rewrite(BaseModel):
    title: str = Field(min_length=8, max_length=200)
    body: str = Field("", max_length=2000)
    changed: bool = True


def _asker_text(user: User) -> str:
    p = user.profile
    if not p:
        return "a student"
    if p.type == "alumni":
        return f"an alumnus{f' ({p.graduation_year})' if p.graduation_year else ''}"
    return f"a {ordinal(p.year)}-year {p.branch or ''} student".replace("  ", " ") if p.year else "a student"


_VAGUE = re.compile(r"^(how|what|any|tips|help|guide|doubt)\b.{0,25}$", re.I)


def offline_rewrite(user: User, title: str, body: str, topic: str, company: str | None) -> Rewrite:
    """No LLM: make short, vague titles specific using the asker's year/branch, topic and company."""
    t = title.strip().rstrip("?.! ")
    if len(t.split()) >= 7 and not _VAGUE.match(t):
        return Rewrite(title=(t[0].upper() + t[1:] + "?")[:200], body=body.strip(), changed=False)
    p = user.profile
    who = (f"a {ordinal(p.year)}-year {p.branch} student" if p and p.type == "student" and p.year and p.branch
           else "someone in my position")
    what = {"internships": "internship", "placements": "placement", "hackathons": "hackathon",
            "gate": "GATE", "higher_studies": "higher studies applications", "courses": "course and elective",
            "projects": "project", "clubs": "club"}.get(topic, "")
    target = " ".join(x for x in [company, what, "process" if what and topic in ("internships", "placements") else ""] if x)
    if re.search(r"\bprepar", t, re.I) or _VAGUE.match(t):
        new = f"How should {who} prepare for {('the ' + target) if company else (target or 'this')}?"
    else:
        new = f"{t[0].upper() + t[1:]}{f' ({target})' if target else ''}?"
    return Rewrite(title=new[:200], body=body.strip(), changed=new.rstrip("?") != t)


def rewrite_question(user: User, title: str, body: str, topic: str, company: str | None) -> tuple[Rewrite, str]:
    s = get_settings()
    if s.llm_enabled:
        prompt = render_prompt("rewrite_question", asker=_asker_text(user), topic=TOPICS.get(topic, topic),
                               company=company or "(none)", title=title, body=body or "(empty)")
        try:
            return complete_json(prompt, Rewrite), s.llm_model
        except LLMError as exc:
            log.warning("Question rewrite failed, using offline rewrite: %s", exc)
    return offline_rewrite(user, title, body, topic, company), "offline"


# --- Badges -----------------------------------------------------------------------------------------

BADGE_RULES = [
    ("First Answer", lambda answers, votes, alumni: answers >= 1),
    ("Helper", lambda answers, votes, alumni: votes >= 5),
    ("Top Helper", lambda answers, votes, alumni: votes >= 20),
    ("Alumni Mentor", lambda answers, votes, alumni: alumni and answers >= 5),
]


def award_badges(db: Session, user: User) -> list[str]:
    """Recompute earned badges (never removes a badge once earned). Returns newly earned ones."""
    if not user.profile:
        return []
    answers = db.scalar(select(func.count(Answer.id)).where(Answer.author_id == user.id, Answer.hidden.is_(False))) or 0
    votes = db.scalar(select(func.coalesce(func.sum(Answer.helpful_votes), 0)).where(Answer.author_id == user.id)) or 0
    alumni = user.profile.type == "alumni"
    have = list(user.profile.badges or [])
    new = [name for name, rule in BADGE_RULES if rule(answers, votes, alumni) and name not in have]
    if new:
        user.profile.badges = have + new  # reassign so the JSON column is marked dirty
    return new


# --- Knowledge-base search (RAG) ------------------------------------------------------------------

class RagOut(BaseModel):
    answerable: bool
    answer: str = ""
    cited: list[int] = []


def answer_text(question_title: str, body: str) -> str:
    # The question carries most of what a searcher types, so it's weighted like a title.
    return f"{question_title}. {question_title}. {body[:600]}"


def author_label(db: Session, user: User) -> str:
    campus = db.get(Campus, user.profile.campus_id) if user.profile and user.profile.campus_id else None
    college = db.get(College, user.college_id)
    return badge_text(user, campus.name if campus else None, college.name if college else None) or "a member"


def spoken_label(db: Session, user: User) -> str:
    """Natural phrase for prose, e.g. "A 4th-year CSE student at Amaravati" or "An alumnus (2024) at Acmecloud"."""
    p = user.profile
    if not p:
        return "A member"
    college = db.get(College, user.college_id)
    if p.type == "alumni":
        year = f" ({p.graduation_year})" if p.graduation_year else ""
        of = f" of {college.name}" if college else ""
        return f"An alumnus{of}{year}" + (f", now at {p.company}" if p.company else "")
    campus = db.get(Campus, p.campus_id) if p.campus_id else None
    year = f"{ordinal(p.year)}-year " if p.year else ""
    where = college_label(college.name if college else None, campus.name if campus else None)
    return f"A {year}{p.branch + ' ' if p.branch else ''}student" + (f" at {where}" if where else "")


def retrieve_answers(db: Session, college_id: int | None, query: str, *, answered_by: str | None = None,
                     company_id: int | None = None, topic: str | None = None, branch: str | None = None,
                     campus_id: int | None = None, answerer_year: int | None = None, k: int = 6
                     ) -> list[tuple[Answer, float]]:
    """Top-k stored answers for `query`, applying filters on the question and on who answered."""
    model, vec = embed_one(query)
    q = (select(Answer).join(Question, Question.id == Answer.question_id)
         .where(Answer.hidden.is_(False), Question.hidden.is_(False), Answer.embedding_model == model))
    if college_id:  # answers from one college only; None = everyone
        q = q.where(Question.college_id == college_id)
    if company_id:
        q = q.where(Question.company_id == company_id)
    if topic:
        q = q.where(Question.topic == topic)
    hits = []
    for a in db.scalars(q):
        p = a.author.profile
        if answered_by == "alumni" and (not p or p.type != "alumni"):
            continue
        if answered_by == "students" and (not p or p.type != "student"):
            continue
        if answerer_year and (not p or p.year != answerer_year):
            continue
        if branch and (not p or p.branch != branch):
            continue
        if campus_id and (not p or p.campus_id != campus_id):
            continue
        hits.append((a, cosine(vec, a.embedding)))
    floor = get_settings().rag_min_similarity_hash if model == HASH_MODEL else get_settings().rag_min_similarity
    hits = [(a, s) for a, s in hits if s >= floor]
    # Relevance first; helpful votes break near-ties.
    hits.sort(key=lambda t: t[1] + min(t[0].helpful_votes, 10) * 0.005, reverse=True)
    return hits[:k]


def compose_answer(db: Session, query: str, hits: list[tuple[Answer, float]]) -> tuple[str | None, list[int], str]:
    """Return (answer text with [n] citations, cited indexes (1-based), model). None if not answerable."""
    if not hits:
        return None, [], "none"
    s = get_settings()
    labelled = [(i + 1, a, author_label(db, a.author)) for i, (a, _) in enumerate(hits)]
    if s.llm_enabled:
        block = "\n".join(f"[{n}] ({label}) on \"{a.question.title}\": {a.body[:700]}" for n, a, label in labelled)
        try:
            out = complete_json(render_prompt("community_answer", query=query, answers=block), RagOut)
            cited = sorted({c for c in out.cited if 1 <= c <= len(hits)})
            found = {int(n) for n in re.findall(r"\[(\d+)\]", out.answer)}
            if out.answerable and out.answer and found and found <= set(range(1, len(hits) + 1)):
                return out.answer, sorted(found | set(cited)), s.llm_model
            if not out.answerable:
                return None, [], s.llm_model
            log.info("RAG answer had missing/invalid citations; using extractive answer")
        except LLMError as exc:
            log.warning("RAG synthesis failed, using extractive answer: %s", exc)
    # Extractive fallback: quote the best answers' opening sentences, each with its citation.
    lines = []
    for n, a, _ in labelled[:3]:
        first = re.split(r"(?<=[.!?])\s+", a.body.strip())[0][:260]
        lines.append(f"{spoken_label(db, a.author)} said: “{first}” [{n}]")
    return " ".join(lines), [n for n, _, _ in labelled[:3]], "extractive"


def company_name(db: Session, company_id: int | None) -> str | None:
    c = db.get(Company, company_id) if company_id else None
    return c.name if c else None


def voted_ids(db: Session, user: User | None, answer_ids: list[int]) -> set[int]:
    if not user or not answer_ids:
        return set()
    return set(db.scalars(select(HelpfulVote.answer_id).where(HelpfulVote.user_id == user.id,
                                                              HelpfulVote.answer_id.in_(answer_ids))))


def dumps(obj) -> str:
    return json.dumps(obj, ensure_ascii=False)
