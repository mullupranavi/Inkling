"""Deduplication: group raw items that describe the same story.

Layer 1 (exact): normalised URL — handled at insert time by the unique index.
Layer 2 (fuzzy): cosine similarity of title+excerpt embeddings. If a new item is
more similar than `threshold` to any recent item, it joins that item's story.
"""
from dataclasses import dataclass

from app.services.embeddings import cosine


@dataclass
class Candidate:
    """A recent item that already belongs to a story."""

    story_id: int
    embedding: list[float]


def find_matching_story(embedding: list[float], candidates: list[Candidate], threshold: float) -> int | None:
    """Return the story_id of the most similar candidate above `threshold`, else None."""
    best_id, best_sim = None, threshold
    for cand in candidates:
        sim = cosine(embedding, cand.embedding)
        if sim > best_sim:
            best_id, best_sim = cand.story_id, sim
    return best_id


def embedding_text(title: str, excerpt: str | None) -> str:
    """What we embed: the title carries most of the signal, so it's weighted by repetition."""
    return f"{title}. {title}. {(excerpt or '')[:300]}"
