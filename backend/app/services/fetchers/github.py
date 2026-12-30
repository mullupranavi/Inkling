"""Trending GitHub repos via the official search API.

GitHub has no official "Trending" API and its terms discourage scraping, so we
approximate it: repos created in the last 7 days, sorted by stars.
`source.url` may hold an optional language filter, e.g. "python".
"""
from datetime import datetime, timedelta, timezone

import httpx

from app.core.config import get_settings
from app.services.fetchers.base import FetchedItem, Fetcher, clean_excerpt


class GitHubTrendingFetcher(Fetcher):
    type = "github"
    limit = 25

    def fetch(self) -> list[FetchedItem]:
        since = (datetime.now(timezone.utc) - timedelta(days=7)).strftime("%Y-%m-%d")
        query = f"created:>{since}"
        if self.source_url and self.source_url not in ("trending", "*"):
            query += f" language:{self.source_url}"
        headers = {"Accept": "application/vnd.github+json"}
        if token := get_settings().github_token:
            headers["Authorization"] = f"Bearer {token}"
        resp = httpx.get("https://api.github.com/search/repositories", headers=headers, timeout=20,
                         params={"q": query, "sort": "stars", "order": "desc", "per_page": self.limit})
        resp.raise_for_status()
        items = []
        for repo in resp.json().get("items", []):
            desc = repo.get("description") or ""
            items.append(FetchedItem(
                external_id=f"gh:{repo['id']}",
                title=f"{repo['full_name']}: {desc}"[:300] if desc else repo["full_name"],
                url=repo["html_url"],
                excerpt=clean_excerpt(f"{desc} Language: {repo.get('language') or 'n/a'}. "
                                      f"Stars: {repo.get('stargazers_count', 0)}."),
                score=int(repo.get("stargazers_count", 0)),
                comments=int(repo.get("forks_count", 0)),
                published_at=datetime.fromisoformat(repo["created_at"].replace("Z", "+00:00")),
            ))
        return items
