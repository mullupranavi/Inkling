from unittest.mock import patch

from sqlalchemy import select

from app.models import Campus, College, Source, Story, StoryTranslation
from app.services.fetchers import FetchedItem
from app.services.pipeline import run_pipeline
from app.services.translate import TranslationOut, script_share, LANGS
from tests.test_community import ask, make_user, people, world  # noqa: F401  (fixtures)

ADMIN = {"X-Admin-Token": "test-admin"}


def load_news(db):
    db.add(Source(name="HN", type="hn", url="x", credibility_score=0.8))
    db.commit()
    titles = ["Python interview tips for freshers", "Kubernetes outage postmortem", "Rust 2.0 release notes"]
    run_pipeline(db, fetch=lambda s: [FetchedItem(t, f"https://example.com/{i}", score=10 + i,
                                                  excerpt=f"Details on {t.lower()}.") for i, t in enumerate(titles)])


def test_translation_needs_llm(client, db, world):
    load_news(db)
    sid = db.scalar(select(Story.id))
    r = client.get(f"/stories/{sid}/translate", params={"lang": "te"})
    assert r.status_code == 503 and "switched on" in r.json()["detail"]
    assert client.get("/status").json()["ai_enabled"] is False
    assert client.get(f"/stories/{sid}/translate", params={"lang": "fr"}).status_code == 422


def test_translation_cached_and_script_checked(client, db, world, monkeypatch):
    from app.core.config import get_settings
    load_news(db)
    sid = db.scalar(select(Story.id))
    monkeypatch.setattr(get_settings(), "llm_api_key", "k")
    wrong = TranslationOut(summary="This is still English, not Telugu at all.", why_it_matters="Still English.")
    right = TranslationOut(summary="ఇది విద్యార్థులకు ఉపయోగపడే Python interview గైడ్.", why_it_matters="ఇంటర్వ్యూలకు ఉపయోగం.")
    with patch("app.services.translate.complete_json", side_effect=[wrong, right]) as llm:
        body = client.get(f"/stories/{sid}/translate", params={"lang": "te"}).json()
    assert body["summary"] == right.summary and llm.call_count == 2
    with patch("app.services.translate.complete_json") as llm:  # second request: cache, no LLM call
        assert client.get(f"/stories/{sid}/translate", params={"lang": "te"}).json()["summary"] == right.summary
        llm.assert_not_called()
    assert db.scalar(select(StoryTranslation.lang)) == "te"


def test_script_share():
    assert script_share("नमस्ते API दुनिया", LANGS["hi"][2]) > 0.5
    assert script_share("hello world", LANGS["te"][2]) == 0


def test_metrics(client, db, people):
    load_news(db)
    q = ask(client, people["asker"], db, target_who="seniors")
    client.post(f"/questions/{q['id']}/answers", headers=people["senior"],
                json={"body": "Practise graphs and DP daily; the OA is about 90 minutes long."})
    client.post(f"/questions/{q['id']}/answers", headers=people["alum"],
                json={"body": "It was two coding questions plus networking MCQs when I took it."})
    ask(client, people["asker"], db)  # unanswered
    client.get("/digest/today", headers=people["asker"])
    client.get("/digest/today", headers=people["senior"])
    client.post("/community/search", json={"query": "Zscaler OA preparation"})
    client.post("/community/search", json={"query": "hostel food timings"})
    assert client.get("/admin/metrics").status_code == 403
    m = client.get("/admin/metrics", headers=ADMIN).json()
    t = m["totals"]
    assert len(m["days"]) == 14 and m["series"]["stories"][-1] == 3 == t["stories"]
    assert t["dau_today"] == 2 and t["onboarded_users"] == 5 and t["digest_open_rate_today"] == 0.4
    assert t["questions"] == 2 and t["answer_rate"] == 0.5 and t["knowledge_base_answers"] == 2
    assert t["median_hours_to_first_answer"] is not None
    assert m["answers_by_type"]["seniors"] == 1 and m["answers_by_type"]["alumni"] == 1
    assert t["searches"] == 2 and t["search_found_rate"] == 0.5
    assert m["recent_runs"][0]["stories_summarized"] == 3
