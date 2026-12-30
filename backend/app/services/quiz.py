"""Weekly quiz: 5 multiple-choice questions from the week's top stories, generated once per week."""
import json
import logging
import random
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import Quiz, Story
from app.services.categories import CATEGORIES
from app.services.llm import LLMError, complete_json, render_prompt

log = logging.getLogger(__name__)
QUESTIONS = 5


class QuizQuestion(BaseModel):
    story_id: int
    question: str = Field(min_length=10, max_length=400)
    options: list[str] = Field(min_length=4, max_length=4)
    answer_index: int = Field(ge=0, le=3)
    explanation: str = Field(min_length=5, max_length=500)

    @field_validator("options")
    @classmethod
    def _distinct(cls, v: list[str]) -> list[str]:
        if len({o.strip().lower() for o in v}) != 4:
            raise ValueError("options must be 4 different answers")
        return [o.strip() for o in v]


class QuizLLM(BaseModel):
    questions: list[QuizQuestion]

    @model_validator(mode="after")
    def _five(self):
        if len(self.questions) != QUESTIONS:
            raise ValueError(f"need exactly {QUESTIONS} questions")
        return self


def week_key(now: datetime | None = None) -> str:
    local = (now or datetime.now(timezone.utc)).astimezone(ZoneInfo(get_settings().timezone))
    year, week, _ = local.isocalendar()
    return f"{year}-W{week:02d}"


def _week_stories(db: Session) -> list[Story]:
    since = datetime.now(timezone.utc) - timedelta(days=7)
    stories = list(db.scalars(select(Story).where(Story.summary.is_not(None), Story.created_at >= since)
                              .order_by(Story.rank_score.desc()).limit(12)))
    # One story per category first, so the quiz covers different areas.
    picked, seen = [], set()
    for st in stories:
        if st.category not in seen:
            picked.append(st)
            seen.add(st.category)
    picked += [st for st in stories if st not in picked]
    return picked[:8]


def offline_quiz(stories: list[Story]) -> QuizLLM:
    """Without an LLM: 'which area is this story about?' questions, answerable from the digest."""
    qs = []
    for st in stories[:QUESTIONS]:
        rng = random.Random(st.id)  # deterministic per story
        wrong = rng.sample([c for c in CATEGORIES if c != st.category], 3)
        options = wrong + [st.category]
        rng.shuffle(options)
        qs.append(QuizQuestion(
            story_id=st.id, question=f"This week's story “{st.title}” is mainly about which area?",
            options=options, answer_index=options.index(st.category),
            explanation=f"It's {'an' if st.category[0] in 'AEIOU' else 'a'} {st.category} story. "
                        f"{st.why_it_matters or ''}".strip()))
    return QuizLLM(questions=qs)


def get_or_create_quiz(db: Session) -> Quiz | None:
    """This week's quiz, generating it on first request. None if there aren't enough stories yet."""
    key = week_key()
    quiz = db.scalar(select(Quiz).where(Quiz.week == key))
    if quiz:
        return quiz
    stories = _week_stories(db)
    if len(stories) < QUESTIONS:
        return None
    s = get_settings()
    result, model = None, "offline"
    if s.llm_enabled:
        payload = json.dumps([{"id": st.id, "title": st.title, "category": st.category, "summary": st.summary}
                              for st in stories], ensure_ascii=False)
        try:
            result = complete_json(render_prompt("weekly_quiz", stories=payload), QuizLLM)
            valid_ids = {st.id for st in stories}
            if any(q.story_id not in valid_ids for q in result.questions):
                raise LLMError("quiz referenced a story that isn't in this week's list")
            model = s.llm_model
        except LLMError as exc:
            log.warning("Quiz generation failed, using offline quiz: %s", exc)
            result = None
    if result is None:
        result = offline_quiz(stories)
    quiz = Quiz(week=key, questions_json=[q.model_dump() for q in result.questions], model=model)
    db.add(quiz)
    db.commit()
    return quiz
