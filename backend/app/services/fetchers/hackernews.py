"""Hacker News via the official Firebase API (no key needed)."""
import logging
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import httpx

from app.services.fetchers.base import FetchedItem, Fetcher, clean_excerpt

log = logging.getLogger(__name__)
API = "https://hacker-news.firebaseio.com/v0"


class HackerNewsFetcher(Fetcher):
    type = "hn"
    limit = 60

    def fetch(self) -> list[FetchedItem]:
        with httpx.Client(timeout=20) as client:
            ids = client.get(f"{API}/topstories.json").raise_for_status().json()[: self.limit]

            def get(item_id: int):
                try:
                    return client.get(f"{API}/item/{item_id}.json").raise_for_status().json()
                except httpx.HTTPError as exc:
                    log.debug("HN item %s failed: %s", item_id, exc)
                    return None

            with ThreadPoolExecutor(max_workers=8) as pool:
                raw = list(pool.map(get, ids))

        items = []
        for it in raw:
            if not it or it.get("type") != "story" or it.get("dead") or it.get("deleted"):
                continue
            discussion = f"https://news.ycombinator.com/item?id={it['id']}"
            items.append(FetchedItem(
                external_id=f"hn:{it['id']}",
                title=it.get("title", "").strip(),
                url=it.get("url") or discussion,  # Ask HN posts have no external URL
                discussion_url=discussion,
                excerpt=clean_excerpt(it.get("text")),
                score=int(it.get("score", 0)),
                comments=int(it.get("descendants", 0)),
                published_at=datetime.fromtimestamp(it.get("time", 0), tz=timezone.utc),
            ))
        return items
