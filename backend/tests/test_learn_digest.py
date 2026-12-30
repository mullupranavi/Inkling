from unittest.mock import patch

import pytest
from sqlalchemy import func, select

from app.models import Campus, College, LearnCard, Source
from app.services.fetchers import FetchedItem
from app.services.learn import LearnCardLLM, Levels, Resource, is_trusted, safe_resource
from app.services.pipeline import run_pipeline

TITLES = [
    ("New LLM fine-tuning trick for transformers", "AI/ML"),
    ("Neural network inference on phones gets faster", "AI/ML"),
    ("PyTorch model training tips", "AI/ML"),
    ("GPT agents and RAG embeddings guide", "AI/ML"),
    ("LeetCode dynamic programming interview patterns", "DSA & Interviews"),
    ("Critical CVE patched in OpenSSL", "Security"),
    ("Kubernetes and Docker deployment outage postmortem", "Cloud/DevOps"),
    ("React and CSS layout tricks for frontend devs", "Web Dev"),
    ("Startup raises seed funding round", "Startups"),
]


@pytest.fixture
def loaded(db):
    c = College(name="Amrita Vishwa Vidyapeetham", student_email_domains="students.amrita.edu")
    c.campuses = [Campus(name="Amaravati")]
    db.add_all([c, Source(name="HN", type="hn", url="x", credibility_score=0.8)])
    db.commit()
    items = [FetchedItem(t, f"https://example.com/{i}", score=100 - i * 5, excerpt=f"Details about {t.lower()}.")
             for i, (t, _) in enumerate(TITLES)]
    run_pipeline(db, fetch=lambda s: items)
    return c


def login(client):
    email = "s@am.students.amrita.edu"
    code = client.post("/auth/register", json={"name": "Sita", "email": email, "type": "student", "college": "Amrita Vishwa Vidyapeetham"}).json()["dev_otp"]
    token = client.post("/auth/verify-otp", json={"email": email, "code": code}).json()["token"]
    return {"Authorization": f"Bearer {token}"}


def test_digest_caps_one_category(client, loaded):
    cats = [s["category"] for s in client.get("/digest/today").json()["stories"]]
    assert cats.count("AI/ML") <= 3


def test_digest_personalised_by_interest_and_counts_streak(client, loaded):
    h = login(client)
    client.put("/me", headers=h, json={"interests": ["Startups"]})
    body = client.get("/digest/today", headers=h).json()
    assert body["personalized"] is True and body["streak"] == 1
    startup = next(s for s in body["stories"] if s["category"] == "Startups")
    assert startup["for_you"] is True
    # The low-ranked startup story only makes the cut (or moves up) because of the interest boost.
    anon_ids = [s["id"] for s in client.get("/digest/today").json()["stories"]]
    mine = [s["id"] for s in body["stories"]]
    assert startup["id"] not in anon_ids or mine.index(startup["id"]) <= anon_ids.index(startup["id"])


def test_learn_cards_pregenerated_and_cached(client, loaded, db):
    assert db.scalar(select(func.count(LearnCard.id))) >= 3 * 5
    sid = client.get("/digest/today").json()["stories"][0]["id"]
    levels = {lvl: client.get(f"/stories/{sid}/learn", params={"level": lvl}).json()
              for lvl in ("beginner", "intermediate", "advanced")}
    assert len({c["explanation"] for c in levels.values()}) == 3
    assert levels["beginner"]["resource_url"].startswith("https://")
    assert 2 <= len(levels["beginner"]["interview_points"]) <= 3
    assert client.get(f"/stories/{sid}/learn", params={"level": "expert"}).status_code == 422


def test_llm_learn_card_with_invented_link_falls_back(db, loaded, monkeypatch):
    from app.core.config import get_settings
    monkeypatch.setattr(get_settings(), "verify_resource_links", False)
    res = safe_resource(Resource(title="Some page", url="https://totally-made-up.dev/page"), "attention", "https://example.com/a")
    assert res.url.startswith("https://www.youtube.com/results?search_query=attention")
    ok = safe_resource(Resource(title="MDN", url="https://developer.mozilla.org/en-US/docs/Web"), "html", "https://e.com")
    assert ok.url.startswith("https://developer.mozilla.org")
    assert not is_trusted("http://developer.mozilla.org/")  # must be https
    assert not is_trusted("https://developer.mozilla.org.evil.com/")


def test_learn_card_uses_llm_when_configured(client, loaded, db, monkeypatch):
    from app.core.config import get_settings
    from app.models import Story
    monkeypatch.setattr(get_settings(), "llm_api_key", "k")
    monkeypatch.setattr(get_settings(), "verify_resource_links", False)
    story = db.scalars(select(Story).order_by(Story.rank_score)).first()  # lowest ranked: no cached card
    db.query(LearnCard).filter(LearnCard.story_id == story.id).delete()
    db.commit()
    fake = LearnCardLLM(concept="Seed funding", levels=Levels(beginner="b" * 50, intermediate="i" * 50,
                                                                advanced="a" * 50),
                        resource=Resource(title="YC Library", url="https://www.ycombinator.com/library"),
                        task="Write three lines about the customer and the problem.", interview_points=["one", "two"])
    with patch("app.services.learn.complete_json", return_value=fake):
        card = client.get(f"/stories/{story.id}/learn?level=advanced").json()
    assert card["concept"] == "Seed funding" and card["generic"] is False and card["explanation"] == "a" * 50


def test_weekly_quiz_flow(client, loaded):
    quiz = client.get("/quiz/current").json()
    assert len(quiz["questions"]) == 5 and quiz["attempt"] is None
    assert all(len(q["options"]) == 4 for q in quiz["questions"])
    assert len({q["story_id"] for q in quiz["questions"]}) == 5
    assert client.post(f"/quiz/{quiz['id']}/attempt", json={"answers": [0] * 5}).status_code == 401
    h = login(client)
    assert client.post(f"/quiz/{quiz['id']}/attempt", headers=h, json={"answers": [0, 1]}).status_code == 422
    result = client.post(f"/quiz/{quiz['id']}/attempt", headers=h, json={"answers": [0, 1, 2, 3, None]}).json()
    assert result["total"] == 5 and 0 <= result["score"] <= 4
    again = client.get("/quiz/current", headers=h).json()
    assert again["attempt"]["score"] == result["score"] and again["participants"] == 1
    assert client.post(f"/quiz/{quiz['id']}/attempt", headers=h, json={"answers": [0] * 5}).status_code == 409


def test_quiz_needs_five_stories(client, db):
    assert client.get("/quiz/current").status_code == 404


def test_telegram_link_and_due(client, loaded):
    h = login(client)
    client.put("/me", headers=h, json={"digest_time": "07:15"})
    code = client.post("/me/telegram-code", headers=h).json()["code"]
    bot = {"X-Bot-Token": "test-bot"}
    assert client.post("/bot/link", headers=bot, json={"chat_id": "555", "code": "123"}).status_code == 400
    assert client.post("/bot/link", headers=bot, json={"chat_id": "555", "code": code}).json()["linked"] is True
    client.post("/bot/subscribers", headers=bot, json={"chat_id": "777"})
    assert client.get("/bot/due", headers=bot, params={"hhmm": "07:15"}).json() == ["555"]
    assert client.get("/bot/due", headers=bot, params={"hhmm": "08:00"}).json() == ["777"]
    d = client.get("/bot/digest/555", headers=bot).json()
    assert d["streak"] == 1 and len(d["stories"]) == 7
