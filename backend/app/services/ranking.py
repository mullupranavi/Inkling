"""Story ranking.

rank = 100 * ( w_e * engagement + w_r * recency + w_c * credibility + w_s * relevance )

Every component is scaled to 0..1 so the weights in config are easy to reason about.
"""
import math
from dataclasses import dataclass
from datetime import datetime, timezone

from app.core.config import get_settings

# RSS feeds carry no votes/comments. Giving them zero would bury every blog post,
# so items without engagement data get a neutral baseline instead.
NO_ENGAGEMENT_BASELINE = 0.35
MULTI_SOURCE_BONUS = 0.08  # per extra source covering the same story
MULTI_SOURCE_CAP = 0.24
NEUTRAL_RELEVANCE = 5.0     # used until the LLM has scored a story


@dataclass
class ItemSignal:
    source_type: str
    score: int
    comments: int
    credibility: float
    published_at: datetime
    source_name: str = ""


@dataclass
class RankParts:
    engagement: float
    recency: float
    credibility: float
    relevance: float  # 0..10
    total: float


def engagement_component(score: int, comments: int, reference: float) -> float:
    """Log-scaled engagement relative to a per-source reference (e.g. the run's max)."""
    raw = max(score, 0) + 2 * max(comments, 0)  # a comment signals more interest than a vote
    if raw == 0:
        return 0.0
    ref = max(reference, 10.0)
    return min(1.0, math.log1p(raw) / math.log1p(ref))


def recency_component(published_at: datetime, now: datetime | None = None, half_life_hours: float = 24.0) -> float:
    """Exponential decay: 1.0 now, 0.5 after one half-life, 0.25 after two..."""
    now = now or datetime.now(timezone.utc)
    if published_at.tzinfo is None:
        published_at = published_at.replace(tzinfo=timezone.utc)
    age_h = max(0.0, (now - published_at).total_seconds() / 3600)
    return 0.5 ** (age_h / half_life_hours)


def rank_story(items: list[ItemSignal], relevance: float | None, references: dict[str, float],
               now: datetime | None = None) -> RankParts:
    """Combine all signals for a story's items into one score."""
    s = get_settings()
    if not items:
        return RankParts(0, 0, 0, relevance or 0, 0)

    engagements = []
    for it in items:
        if it.score == 0 and it.comments == 0 and it.source_type == "rss":
            engagements.append(NO_ENGAGEMENT_BASELINE)
        else:
            engagements.append(engagement_component(it.score, it.comments, references.get(it.source_type, 100)))
    distinct_sources = len({it.source_name or it.source_type for it in items})
    engagement = min(1.0, max(engagements) + min(MULTI_SOURCE_CAP, MULTI_SOURCE_BONUS * (distinct_sources - 1)))

    newest = max(it.published_at.replace(tzinfo=it.published_at.tzinfo or timezone.utc) for it in items)
    recency = recency_component(newest, now, s.recency_half_life_hours)
    credibility = max(it.credibility for it in items)
    rel = NEUTRAL_RELEVANCE if relevance is None else max(0.0, min(10.0, relevance))

    total = 100 * (s.w_engagement * engagement + s.w_recency * recency
                   + s.w_credibility * credibility + s.w_relevance * rel / 10)
    return RankParts(round(engagement, 4), round(recency, 4), round(credibility, 4), rel, round(total, 3))


def engagement_references(items: list[ItemSignal]) -> dict[str, float]:
    """Per-source-type reference value: the 90th percentile of raw engagement this window.

    Using a percentile (not the max) stops one viral post from flattening everyone else.
    """
    by_type: dict[str, list[int]] = {}
    for it in items:
        by_type.setdefault(it.source_type, []).append(it.score + 2 * it.comments)
    refs = {}
    for t, vals in by_type.items():
        vals.sort()
        refs[t] = float(vals[int(0.9 * (len(vals) - 1))]) or 10.0
    return refs
