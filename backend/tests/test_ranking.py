from datetime import datetime, timedelta, timezone

import pytest

from app.services.categories import guess_category, guess_relevance
from app.services.ranking import (
    NO_ENGAGEMENT_BASELINE,
    ItemSignal,
    engagement_component,
    engagement_references,
    rank_story,
    recency_component,
)

NOW = datetime(2026, 12, 11, 6, 0, tzinfo=timezone.utc)


def sig(score=0, comments=0, hours=0, cred=0.7, typ="hn", name="HN"):
    return ItemSignal(source_type=typ, source_name=name, score=score, comments=comments, credibility=cred,
                      published_at=NOW - timedelta(hours=hours))


def test_recency_halves_every_half_life():
    assert recency_component(NOW, NOW) == pytest.approx(1.0)
    assert recency_component(NOW - timedelta(hours=24), NOW, 24) == pytest.approx(0.5)
    assert recency_component(NOW - timedelta(hours=48), NOW, 24) == pytest.approx(0.25)


def test_engagement_is_log_scaled_and_capped():
    assert engagement_component(0, 0, 100) == 0
    small, big = engagement_component(10, 0, 1000), engagement_component(500, 0, 1000)
    assert 0 < small < big <= 1
    assert engagement_component(10_000, 0, 1000) == 1.0


def test_comments_weigh_more_than_votes():
    assert engagement_component(0, 50, 1000) > engagement_component(50, 0, 1000)


def test_more_relevant_story_ranks_higher_all_else_equal():
    refs = {"hn": 500}
    a = rank_story([sig(score=200, hours=2)], relevance=9, references=refs, now=NOW)
    b = rank_story([sig(score=200, hours=2)], relevance=2, references=refs, now=NOW)
    assert a.total > b.total


def test_fresher_story_ranks_higher_all_else_equal():
    refs = {"hn": 500}
    fresh = rank_story([sig(score=200, hours=1)], 6, refs, NOW)
    old = rank_story([sig(score=200, hours=40)], 6, refs, NOW)
    assert fresh.total > old.total


def test_multi_source_coverage_gets_a_bonus():
    refs = {"hn": 500, "reddit": 500}
    one = rank_story([sig(score=100)], 6, refs, NOW)
    two = rank_story([sig(score=100), sig(score=100, typ="reddit", name="r/x")], 6, refs, NOW)
    assert two.engagement > one.engagement


def test_rss_items_without_votes_get_baseline_not_zero():
    parts = rank_story([sig(typ="rss", name="Blog")], 6, {}, NOW)
    assert parts.engagement == pytest.approx(NO_ENGAGEMENT_BASELINE)


def test_score_is_bounded_0_to_100():
    top = rank_story([sig(score=10**6, comments=10**5, cred=1.0)], 10, {"hn": 100}, NOW)
    assert 0 <= top.total <= 100


def test_references_use_percentile_not_max():
    signals = [sig(score=s) for s in [10, 20, 30, 40, 50, 60, 70, 80, 90, 100_000]]
    assert engagement_references(signals)["hn"] < 100_000


def test_offline_category_and_relevance_heuristics():
    assert guess_category("New LLM fine-tuning trick for transformers") == "AI/ML"
    assert guess_category("Critical CVE patched in OpenSSL") == "Security"
    assert guess_relevance("Internship interview guide for students") > guess_relevance("Quarterly earnings call")
