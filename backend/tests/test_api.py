from unittest.mock import patch

from app.models import Source
from app.services.fetchers import FetchedItem
from app.services.pipeline import run_pipeline
from app.services.summarizer import StorySummary


def _load(db, n=10):
    db.add(Source(name="HN", type="hn", url="topstories", credibility_score=0.8))
    db.commit()
    topics = ["Python interviews", "binary search trees", "React server components", "Rust ownership",
              "GATE preparation", "resume tips", "SQL joins", "graph algorithms", "Linux shell", "Java streams"]
    items = [FetchedItem(f"Kubernetes cloud deployments: {topics[i]}" if i % 2 else f"Learning {topics[i]} the hard way",
                         f"https://example.com/{i}", score=10 * (i + 1),
                         excerpt=f"A write-up about {topics[i]} with examples.")
             for i in range(n)]
    run_pipeline(db, fetch=lambda s: items)


def test_health(client):
    assert client.get("/health").json()["ok"] is True


def test_digest_returns_top_seven_ranked(client, db):
    _load(db)
    body = client.get("/digest/today").json()
    scores = [s["rank_score"] for s in body["stories"]]
    assert len(scores) == 7
    assert scores == sorted(scores, reverse=True)
    assert all(s["summary"] and s["why_it_matters"] and s["url"] for s in body["stories"])


def test_digest_empty_db(client):
    assert client.get("/digest/today").json()["stories"] == []


def test_stories_filter_and_pagination(client, db):
    _load(db)
    page = client.get("/stories?limit=3").json()
    assert page["total"] == 10 and len(page["items"]) == 3
    cloud = client.get("/stories", params={"category": "Cloud/DevOps"}).json()
    assert cloud["total"] > 0 and all(s["category"] == "Cloud/DevOps" for s in cloud["items"])
    assert client.get("/stories", params={"category": "Gossip"}).status_code == 422
    assert client.get("/stories", params={"q": "Kubernetes"}).json()["total"] == 5


def test_story_detail_has_sources_and_rank(client, db):
    _load(db, 2)
    sid = client.get("/stories").json()["items"][0]["id"]
    body = client.get(f"/stories/{sid}").json()
    assert body["sources"][0]["source"] == "HN"
    assert set(body["rank"]) == {"engagement", "recency", "credibility", "relevance"}
    assert client.get("/stories/9999").status_code == 404


def test_summaries_are_cached_not_regenerated(db):
    """Once a story has a summary, later pipeline runs must not call the summariser again."""
    _load(db, 3)
    with patch("app.services.pipeline.summarize_story") as summarize:
        run_pipeline(db, fetch=lambda s: [])
    summarize.assert_not_called()


def test_llm_summary_used_when_configured(db, monkeypatch):
    from app.core.config import get_settings
    monkeypatch.setattr(get_settings(), "llm_api_key", "test")
    fake = StorySummary(summary="A short, faithful summary of the story.", why_it_matters="Helps with interviews.",
                        category="DSA & Interviews")
    with patch("app.services.summarizer.complete_json", return_value=fake), \
         patch("app.services.pipeline.score_relevance"), \
         patch("app.services.pipeline.prepare_learn_cards"):
        _load(db, 1)
    from sqlalchemy import select
    from app.models import Story
    story = db.scalar(select(Story))
    assert story.summary == fake.summary and story.category == "DSA & Interviews"


def test_bot_endpoints_require_token(client):
    assert client.get("/bot/subscribers").status_code == 422
    assert client.get("/bot/subscribers", headers={"X-Bot-Token": "wrong"}).status_code == 401
    h = {"X-Bot-Token": "test-bot"}
    client.post("/bot/subscribers", json={"chat_id": "42"}, headers=h)
    assert client.get("/bot/subscribers", headers=h).json() == ["42"]
    client.delete("/bot/subscribers/42", headers=h)
    assert client.get("/bot/subscribers", headers=h).json() == []
