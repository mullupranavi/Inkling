"""Generic RSS/Atom fetcher for tech blogs and Indian tech news sites."""
from datetime import datetime, timezone
from time import mktime

import feedparser
import httpx

from app.core.config import get_settings
from app.services.fetchers.base import FetchedItem, Fetcher, clean_excerpt


class RSSFetcher(Fetcher):
    type = "rss"
    limit = 30

    def fetch(self) -> list[FetchedItem]:
        resp = httpx.get(self.source_url, headers={"User-Agent": get_settings().reddit_user_agent},
                         timeout=20, follow_redirects=True)
        resp.raise_for_status()
        feed = feedparser.parse(resp.content)
        items = []
        for e in feed.entries[: self.limit]:
            if not e.get("link") or not e.get("title"):
                continue
            stamp = e.get("published_parsed") or e.get("updated_parsed")
            published = datetime.fromtimestamp(mktime(stamp), tz=timezone.utc) if stamp else datetime.now(timezone.utc)
            items.append(FetchedItem(
                external_id=e.get("id") or e.link,
                title=e.title.strip(),
                url=e.link,
                excerpt=clean_excerpt(e.get("summary") or e.get("description")),
                # RSS has no engagement data; slash:comments is used when a feed provides it.
                comments=int(e.get("slash_comments", 0) or 0),
                published_at=published,
            ))
        return items
