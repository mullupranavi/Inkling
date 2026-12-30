"""Company radar: match stories to companies and tag the kind of update.

Matching is deliberately simple and predictable (no LLM): a company matches when its name or an
alias appears as a whole word, case-sensitively, in the story title or the start of an excerpt.
Case-sensitive matching keeps "Apple" the company apart from "apple", and "Meta" apart from
"meta-learning". Admins add aliases for other spellings.
"""
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import Company, RawItem, Story, StoryCompany

# Order matters: the first pattern that matches wins.
SIGNALS: list[tuple[str, re.Pattern]] = [
    ("layoff", re.compile(r"\blay\s?-?offs?\b|\blays? off\b|\blaid off\b|\bjob cuts?\b|\bcuts? [\d,]+ (?:jobs|roles|employees)\b|"
                          r"\bretrench|\bdownsiz", re.I)),
    ("internship", re.compile(r"\bintern(?:ship)?s?\b|\bsummer (?:analyst|associate)\b", re.I)),
    ("hiring", re.compile(r"\bhir(?:e|es|ing)\b|\brecruit|\bopenings?\b|\bjob drive\b|\bplacement drive\b|"
                          r"\bfreshers?\b|\bnew grads?\b|\boff-?campus\b|\bon-?campus\b", re.I)),
]


def slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def classify_signal(text: str) -> str:
    for name, pattern in SIGNALS:
        if pattern.search(text):
            return name
    return "news"


@dataclass
class Matcher:
    company_id: int
    pattern: re.Pattern


def build_matchers(companies: list[Company]) -> list[Matcher]:
    out = []
    for c in companies:
        names = sorted({c.name, *(c.aliases or [])}, key=len, reverse=True)
        alt = "|".join(re.escape(n) for n in names if n.strip())
        # Whole word, not glued to a hyphenated word ("Meta-learning") or a domain ("google.com/...").
        out.append(Matcher(c.id, re.compile(rf"(?<![\w-])(?:{alt})(?![\w-]|\.[a-z])")))
    return out


def story_text(story: Story) -> tuple[str, str]:
    body = " ".join((it.excerpt or "")[:400] for it in story.items)
    titles = " ".join({story.title, *(it.title for it in story.items)})
    return titles, body


def match_story(story: Story, matchers: list[Matcher]) -> list[tuple[int, str, bool]]:
    """[(company_id, signal, mentioned_in_title)] for every company the story mentions."""
    titles, body = story_text(story)
    hits = []
    for m in matchers:
        in_title = bool(m.pattern.search(titles))
        if in_title or m.pattern.search(body):
            hits.append((m.company_id, classify_signal(f"{titles} {body}"), in_title))
    return hits


def link_stories(db: Session, stories: list[Story], companies: list[Company] | None = None) -> int:
    """Add missing StoryCompany rows for `stories`. Idempotent. Returns how many links were added."""
    if companies is None:
        companies = list(db.scalars(select(Company)))
    if not companies or not stories:
        return 0
    matchers = build_matchers(companies)
    existing = set(db.execute(select(StoryCompany.story_id, StoryCompany.company_id)
                              .where(StoryCompany.story_id.in_([s.id for s in stories]))).all())
    added = 0
    for st in stories:
        for company_id, signal, in_title in match_story(st, matchers):
            if (st.id, company_id) not in existing:
                db.add(StoryCompany(story_id=st.id, company_id=company_id, signal=signal, in_title=in_title))
                existing.add((st.id, company_id))
                added += 1
    db.flush()
    return added


def backfill_company(db: Session, company: Company, days: int = 30) -> int:
    """Run matching for one (new or edited) company over recent stories."""
    since = datetime.now(timezone.utc) - timedelta(days=days)
    stories = list(db.scalars(select(Story).where(Story.created_at >= since)
                              .options(selectinload(Story.items).selectinload(RawItem.source))))
    added = link_stories(db, stories, [company])
    db.commit()
    return added
