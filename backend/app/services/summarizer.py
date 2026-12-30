"""Story summaries and relevance scores.

With an LLM key: JSON summaries + batch relevance scoring via prompts/.
Without one: an extractive summary from the excerpt and keyword heuristics,
so the whole app still works for free during development.
Results are cached on the Story row and never regenerated.
"""
import json
import logging
import re
from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.core.config import get_settings
from app.models import Story
from app.services.categories import CATEGORIES, guess_category, guess_relevance
from app.services.llm import LLMError, complete_json, render_prompt

log = logging.getLogger(__name__)

CategoryLiteral = Literal["AI/ML", "Web Dev", "DSA & Interviews", "Careers & Hiring", "Open Source",
                          "Cloud/DevOps", "Security", "Startups"]


class StorySummary(BaseModel):
    summary: str = Field(min_length=20, max_length=700)
    why_it_matters: str = Field(min_length=10, max_length=260)
    category: CategoryLiteral

    @field_validator("summary", "why_it_matters")
    @classmethod
    def strip(cls, v: str) -> str:
        return v.strip()


class RelevanceScore(BaseModel):
    id: int
    relevance: float = Field(ge=0, le=10)


class RelevanceBatch(BaseModel):
    scores: list[RelevanceScore]


# --- Offline fallbacks ----------------------------------------------------------------

WHY_TEMPLATES = {
    "AI/ML": "AI tooling moves fast; knowing what changed helps in ML projects and in interview conversations.",
    "Web Dev": "Web stacks shift every year; this tells you what to try in your next project or portfolio.",
    "DSA & Interviews": "Directly useful for coding rounds and the way companies run technical interviews.",
    "Careers & Hiring": "Signals where hiring is heading, which helps you plan internships and placement prep.",
    "Open Source": "Open-source projects like this are a good way to learn real codebases and build a profile.",
    "Cloud/DevOps": "Cloud and DevOps skills appear in most job descriptions; this shows how teams work in practice.",
    "Security": "Security mistakes cost companies dearly; understanding them makes you a more careful engineer.",
    "Startups": "Startups hire many freshers and interns; knowing who is growing helps you spot opportunities.",
}

_SENTENCE = re.compile(r"(?<=[.!?])\s+")


def offline_summary(title: str, excerpt: str | None) -> StorySummary:
    category = guess_category(f"{title} {excerpt or ''}")
    text = (excerpt or "").strip()
    if len(text) < 40:
        summary = f"{title.rstrip('.')}. Open the source for the full details."
    else:
        out, words = [], 0
        for sentence in _SENTENCE.split(text):
            out.append(sentence)
            words += len(sentence.split())
            if words >= 45:
                break
        summary = " ".join(out)
    return StorySummary(summary=summary[:700], why_it_matters=WHY_TEMPLATES[category], category=category)


# --- Public API -----------------------------------------------------------------------

def _story_context(story: Story) -> tuple[str, str]:
    best = story.items[0] if story.items else None
    excerpt = " ".join(filter(None, (it.excerpt for it in story.items[:2])))[:900]
    source = best.source.name if best and best.source else "unknown"
    return excerpt, source


def summarize_story(story: Story) -> None:
    """Fill summary/why_it_matters/category on `story` (no-op if already summarized)."""
    if story.summarized_at:
        return
    s = get_settings()
    excerpt, source = _story_context(story)
    result, model = None, "offline"
    if s.llm_enabled:
        prompt = render_prompt("summarize_story", title=story.title, source=source,
                               excerpt=excerpt or "(none)", categories=", ".join(CATEGORIES))
        try:
            result, model = complete_json(prompt, StorySummary), s.llm_model
        except LLMError as exc:
            log.warning("Summary failed for story %s, using offline summary: %s", story.id, exc)
    if result is None:
        result = offline_summary(story.title, excerpt)
    story.summary = result.summary
    story.why_it_matters = result.why_it_matters
    story.category = result.category
    story.summary_model = model
    story.summarized_at = datetime.now(timezone.utc)


def score_relevance(stories: list[Story]) -> None:
    """Set relevance_score (0..10) on stories that don't have one yet, in batches of 15."""
    todo = [st for st in stories if st.relevance_score is None]
    if not todo:
        return
    s = get_settings()
    for i in range(0, len(todo), 15):
        batch = todo[i:i + 15]
        scored: dict[int, float] = {}
        if s.llm_enabled:
            payload = json.dumps([{"id": st.id, "title": st.title,
                                   "excerpt": (_story_context(st)[0] or "")[:240]} for st in batch],
                                 ensure_ascii=False)
            try:
                result = complete_json(render_prompt("score_relevance", stories=payload), RelevanceBatch)
                scored = {r.id: r.relevance for r in result.scores}
            except LLMError as exc:
                log.warning("Relevance scoring failed, using heuristic: %s", exc)
        for st in batch:
            st.relevance_score = scored.get(st.id, guess_relevance(f"{st.title} {_story_context(st)[0]}"))
