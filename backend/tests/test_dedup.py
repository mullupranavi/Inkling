from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select

from app.models import Source, Story, StoryItem
from app.services.dedup import Candidate, find_matching_story
from app.services.embeddings import cosine, hash_embed
from app.services.fetchers import FetchedItem
from app.services.pipeline import run_pipeline
from app.services.url_normalize import normalize_url


# --- URL normalisation (layer 1) ---

def test_normalize_strips_tracking_www_scheme_and_slash():
    assert normalize_url("https://www.Example.com/post/?utm_source=x&ref=hn#top") == "example.com/post"


def test_normalize_keeps_meaningful_query_sorted():
    assert normalize_url("http://site.com/a?b=2&a=1") == "site.com/a?a=1&b=2"


def test_normalize_aliases_hosts():
    assert normalize_url("https://youtu.be/abc123") == "youtube.com/watch?v=abc123"
    assert normalize_url("https://old.reddit.com/r/x/") == "reddit.com/r/x"


def test_different_pages_stay_different():
    assert normalize_url("https://a.com/one") != normalize_url("https://a.com/two")


# --- Similarity matching (layer 2) ---

def test_find_matching_story_picks_best_above_threshold():
    a, b = [1.0, 0.0], [0.0, 1.0]
    cands = [Candidate(1, a), Candidate(2, b)]
    assert find_matching_story([0.95, 0.05], cands, 0.85) == 1
    assert find_matching_story([0.7, 0.7], cands, 0.85) is None


def test_hash_embedding_similar_titles_score_higher_than_unrelated():
    x = hash_embed("Visual guide to how Git stores commits and trees", 384)
    y = hash_embed("A visual guide to Git internals: commits, trees, blobs", 384)
    z = hash_embed("Startup raises seed funding for payments app", 384)
    assert cosine(x, y) > cosine(x, z) + 0.3


# --- End to end through the pipeline ---

def _sources(db):
    hn = Source(name="HN", type="hn", url="topstories", credibility_score=0.8)
    rd = Source(name="r/programming", type="reddit", url="programming", credibility_score=0.6)
    db.add_all([hn, rd])
    db.commit()


def test_pipeline_groups_same_url_from_two_sources(db):
    _sources(db)
    now = datetime.now(timezone.utc)
    data = {
        "HN": [FetchedItem("Git internals explained", "https://example.com/git?utm_source=hn", score=100,
                           published_at=now)],
        "r/programming": [FetchedItem("Everything about git internals", "https://www.example.com/git/", score=900,
                                      published_at=now - timedelta(hours=1)),
                          FetchedItem("Unrelated post about CSS grids", "https://example.com/css",
                                      published_at=now)],
    }
    run = run_pipeline(db, fetch=lambda s: data[s.name])
    assert run.status == "ok"
    assert run.items_new == 3
    assert run.duplicates_merged == 1
    assert db.scalar(select(func.count(Story.id))) == 2
    assert db.scalar(select(func.count(StoryItem.raw_item_id))) == 3


def test_pipeline_rerun_does_not_duplicate_and_updates_votes(db):
    _sources(db)
    item = FetchedItem("Same post", "https://example.com/p", score=10)
    run_pipeline(db, fetch=lambda s: [item] if s.name == "HN" else [])
    item.score = 50
    run = run_pipeline(db, fetch=lambda s: [item] if s.name == "HN" else [])
    assert run.items_new == 0
    story = db.scalar(select(Story))
    assert story.items[0].score == 50


def test_broken_source_does_not_stop_others(db):
    _sources(db)

    def fetch(source):
        if source.name == "HN":
            raise RuntimeError("HN is down")
        return [FetchedItem("Works fine", "https://example.com/ok")]

    run = run_pipeline(db, fetch=fetch)
    assert run.status == "partial"
    assert "HN is down" in run.errors
    assert run.items_new == 1
