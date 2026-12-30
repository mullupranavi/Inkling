"""Fetcher registry: maps Source.type to the class that knows how to read it."""
from app.services.fetchers.base import FetchedItem, Fetcher
from app.services.fetchers.github import GitHubTrendingFetcher
from app.services.fetchers.hackernews import HackerNewsFetcher
from app.services.fetchers.reddit import RedditFetcher
from app.services.fetchers.rss import RSSFetcher

FETCHERS: dict[str, type[Fetcher]] = {
    "hn": HackerNewsFetcher,
    "reddit": RedditFetcher,
    "rss": RSSFetcher,
    "github": GitHubTrendingFetcher,
}


def get_fetcher(source_type: str, source_url: str) -> Fetcher:
    try:
        return FETCHERS[source_type](source_url)
    except KeyError as exc:
        raise ValueError(f"Unknown source type: {source_type}") from exc


__all__ = ["FetchedItem", "Fetcher", "get_fetcher", "FETCHERS"]
