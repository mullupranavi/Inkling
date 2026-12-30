"""Reddit fetcher.

Uses the official API through PRAW when REDDIT_CLIENT_ID/SECRET are set
(gives real upvote and comment counts). Without credentials it falls back to
the subreddit's public RSS feed, which Reddit publishes for exactly this kind
of reading; RSS has no vote counts, so engagement for those items is 0.
"""
import logging
from datetime import datetime, timezone
from time import mktime

import feedparser
import httpx

from app.core.config import get_settings
from app.services.fetchers.base import FetchedItem, Fetcher, clean_excerpt

log = logging.getLogger(__name__)


class RedditFetcher(Fetcher):
    type = "reddit"
    limit = 30

    @property
    def subreddit(self) -> str:
        return self.source_url.removeprefix("r/").strip("/")

    def fetch(self) -> list[FetchedItem]:
        s = get_settings()
        if s.reddit_client_id and s.reddit_client_secret:
            return self._fetch_api()
        return self._fetch_rss()

    def _fetch_api(self) -> list[FetchedItem]:
        import praw  # imported lazily: only needed when credentials exist

        s = get_settings()
        reddit = praw.Reddit(client_id=s.reddit_client_id, client_secret=s.reddit_client_secret,
                             user_agent=s.reddit_user_agent, check_for_async=False)
        items = []
        for post in reddit.subreddit(self.subreddit).top(time_filter="day", limit=self.limit):
            if post.stickied or post.over_18:
                continue
            permalink = f"https://www.reddit.com{post.permalink}"
            items.append(FetchedItem(
                external_id=f"reddit:{post.id}",
                title=post.title.strip(),
                url=permalink if post.is_self else post.url,
                discussion_url=permalink,
                excerpt=clean_excerpt(post.selftext),
                score=int(post.score),
                comments=int(post.num_comments),
                published_at=datetime.fromtimestamp(post.created_utc, tz=timezone.utc),
            ))
        return items

    def _fetch_rss(self) -> list[FetchedItem]:
        s = get_settings()
        url = f"https://www.reddit.com/r/{self.subreddit}/top/.rss?t=day&limit={self.limit}"
        resp = httpx.get(url, headers={"User-Agent": s.reddit_user_agent}, timeout=20, follow_redirects=True)
        resp.raise_for_status()
        feed = feedparser.parse(resp.content)
        items = []
        for e in feed.entries:
            published = (datetime.fromtimestamp(mktime(e.updated_parsed), tz=timezone.utc)
                         if getattr(e, "updated_parsed", None) else datetime.now(timezone.utc))
            items.append(FetchedItem(
                external_id=f"reddit:{e.get('id', e.link)}",
                title=e.title.strip(),
                url=e.link,
                discussion_url=e.link,
                excerpt=clean_excerpt(e.get("summary")),
                published_at=published,
            ))
        return items
