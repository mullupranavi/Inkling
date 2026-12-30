"""Telugu / Hindi versions of story summaries, generated on request with the LLM and cached.

There is no offline fallback: a bad machine translation is worse than none, so without an
LLM key the endpoint says translation isn't available.
"""
import re

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import Story, StoryTranslation
from app.services.llm import LLMError, complete_json, render_prompt

LANGS = {
    "te": ("Telugu", "Telugu", re.compile(r"[ఀ-౿]")),
    "hi": ("Hindi", "Devanagari", re.compile(r"[ऀ-ॿ]")),
}


class TranslationUnavailable(RuntimeError):
    pass


class TranslationOut(BaseModel):
    summary: str = Field(min_length=10, max_length=2000)
    why_it_matters: str = Field(min_length=5, max_length=800)


def script_share(text: str, pattern: re.Pattern) -> float:
    letters = [c for c in text if c.isalpha()]
    return sum(bool(pattern.match(c)) for c in letters) / max(1, len(letters))


def translate_story(db: Session, story: Story, lang: str) -> StoryTranslation:
    cached = db.get(StoryTranslation, (story.id, lang))
    if cached:
        return cached
    s = get_settings()
    if not s.llm_enabled:
        raise TranslationUnavailable("Telugu and Hindi summaries aren't switched on yet.")
    language, script, pattern = LANGS[lang]
    prompt = render_prompt("translate_summary", language=language, script=script,
                           summary=story.summary or "", why=story.why_it_matters or "")
    for _ in range(2):  # one retry if the model answers in the wrong script
        try:
            out = complete_json(prompt, TranslationOut)
        except LLMError as exc:
            raise TranslationUnavailable("Translation failed. Try again in a minute.") from exc
        # Technical terms stay in English, so require a solid share (not all) of the target script.
        if script_share(out.summary, pattern) >= 0.4:
            row = StoryTranslation(story_id=story.id, lang=lang, summary=out.summary,
                                   why_it_matters=out.why_it_matters, model=s.llm_model)
            db.add(row)
            db.commit()
            return row
    raise TranslationUnavailable("Translation came back in the wrong language. Try again.")
