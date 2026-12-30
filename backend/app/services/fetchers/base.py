"""Common types and helpers for all fetchers."""
import html
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone

EXCERPT_LIMIT = 500  # we only ever keep a short excerpt, never the full article

_TAGS = re.compile(r"<[^>]+>")
_SPACE = re.compile(r"\s+")


@dataclass
class FetchedItem:
    title: str
    url: str
    external_id: str | None = None
    discussion_url: str | None = None
    excerpt: str | None = None
    score: int = 0
    comments: int = 0
    published_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


def clean_excerpt(raw: str | None, limit: int = EXCERPT_LIMIT) -> str | None:
    """Strip HTML, collapse whitespace and cut to `limit` chars on a word boundary."""
    if not raw:
        return None
    text = _SPACE.sub(" ", html.unescape(_TAGS.sub(" ", raw))).strip()
    if len(text) <= limit:
        return text or None
    cut = text[:limit].rsplit(" ", 1)[0]
    return cut + "…"


class Fetcher:
    """Subclasses implement fetch() and return a list of FetchedItem."""

    type: str = ""

    def __init__(self, source_url: str):
        self.source_url = source_url

    def fetch(self) -> list[FetchedItem]:  # pragma: no cover - interface
        raise NotImplementedError
