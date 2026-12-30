from unittest.mock import patch

import pytest
from sqlalchemy import select

from app.models import Campus, College, Company, Notification, User
from app.services.community import RagOut, Rewrite, can_answer, offline_rewrite


@pytest.fixture
def world(db):
    c = College(name="Amrita Vishwa Vidyapeetham", student_email_domains="students.amrita.edu")
    c.campuses = [Campus(name="Amaravati"), Campus(name="Coimbatore")]
    db.add(c)
    db.flush()
    db.add(Company(college_id=c.id, name="Zscaler", slug="zscaler", aliases=[], roadmap=[]))
    db.commit()
    return c


def campus_id(db, name):
    return db.scalar(select(Campus.id).where(Campus.name == name))


def make_user(client, db, email, name, type_="student", college="Amrita Vishwa Vidyapeetham", **profile):
    code = client.post("/auth/register", json={"name": name, "email": email, "type": type_, "college": college}).json()["dev_otp"]
    token = client.post("/auth/verify-otp", json={"email": email, "code": code}).json()["token"]
    h = {"Authorization": f"Bearer {token}"}
    if "campus" in profile:
        profile["campus_id"] = campus_id(db, profile.pop("campus"))
    client.put("/me", headers=h, json={"interests": ["AI/ML"], **profile})
    if type_ == "alumni":  # skip the work-email step in tests
        u = db.scalar(select(User).where(User.email == email))
        u.profile.badges = ["Verified alumni"]
        db.commit()
    return h


@pytest.fixture
def people(client, db, world):
    return {
        "asker": make_user(client, db, "y2@am.students.amrita.edu", "Asha Two", year=2, branch="CSE", campus="Amaravati"),
        "peer": make_user(client, db, "p2@am.students.amrita.edu", "Peer Two", year=2, branch="CSE", campus="Amaravati"),
        "senior": make_user(client, db, "s4@am.students.amrita.edu", "Senior Four", year=4, branch="CSE", campus="Amaravati"),
        "senior_ece": make_user(client, db, "e3@cb.students.amrita.edu", "Ece Three", year=3, branch="ECE", campus="Coimbatore"),
        "alum": make_user(client, db, "ravi@gmail.com", "Ravi Alum", "alumni", graduation_year=2025, branch="CSE",
                          company="Zscaler"),
    }


def ask(client, h, db, **kw):
    body = {"title": "How should I prepare for the Zscaler internship online assessment?", "topic": "internships",
            "company_id": db.scalar(select(Company.id)), **kw}
    r = client.post("/questions", headers=h, json=body)
    assert r.status_code == 201, r.text
    return r.json()


def recipients(db, qid):
    ids = db.scalars(select(Notification.user_id).where(Notification.question_id == qid,
                                                        Notification.kind == "question"))
    return sorted(db.get(User, i).name for i in ids)


# --- Routing ---

def test_routing_by_who(client, db, people):
    assert recipients(db, ask(client, people["asker"], db)["id"]) == ["Ece Three", "Peer Two", "Ravi Alum", "Senior Four"]
    assert recipients(db, ask(client, people["asker"], db, target_who="seniors")["id"]) == ["Ece Three", "Senior Four"]
    assert recipients(db, ask(client, people["asker"], db, target_who="peers")["id"]) == ["Peer Two"]
    assert recipients(db, ask(client, people["asker"], db, target_who="alumni")["id"]) == ["Ravi Alum"]


def test_routing_by_year_branch_campus(client, db, people):
    q = ask(client, people["asker"], db, target_who="seniors", target_branch="CSE",
            target_campus_id=campus_id(db, "Amaravati"))
    assert recipients(db, q["id"]) == ["Senior Four"]
    assert q["target_text"] == "Seniors in CSE at Amaravati"
    assert recipients(db, ask(client, people["asker"], db, target_year="3")["id"]) == ["Ece Three"]
    assert recipients(db, ask(client, people["asker"], db, target_year="graduated")["id"]) == ["Ravi Alum"]


def test_alumni_cannot_target_peers(client, db, people):
    r = client.post("/questions", headers=people["alum"], json={"title": "Which electives help most for security?",
                                                                 "topic": "courses", "target_who": "peers"})
    assert r.status_code == 422


def test_unverified_cannot_ask_or_answer(client, db, people):
    h = make_user(client, db, "new@gmail.com", "New Alum", "alumni", graduation_year=2024, branch="CSE")
    db.scalar(select(User).where(User.email == "new@gmail.com")).verified = False
    db.commit()
    assert client.post("/questions", headers=h, json={"title": "Is the Zscaler OA hard for interns?",
                                                      "topic": "internships"}).status_code == 403


# --- Inbox, answers, notifications ---

def test_inbox_answer_flow(client, db, people):
    q = ask(client, people["asker"], db, target_who="seniors")
    inbox = client.get("/inbox", headers=people["senior"]).json()
    assert [x["id"] for x in inbox["to_answer"]] == [q["id"]] and inbox["unseen"] == 1
    assert client.get("/inbox", headers=people["peer"]).json()["to_answer"] == []
    assert client.post(f"/questions/{q['id']}/answers", headers=people["senior"], json={"body": "short"}).status_code == 422
    a = client.post(f"/questions/{q['id']}/answers", headers=people["senior"],
                    json={"body": "Two DSA questions in 90 minutes, graphs and DP. Practise LeetCode mediums daily."})
    assert a.status_code == 201
    assert client.get("/inbox", headers=people["senior"]).json()["to_answer"] == []  # answered already
    mine = client.get("/inbox", headers=people["asker"]).json()
    assert mine["answers_to_mine"][0]["author"]["name"] == "Senior Four" and mine["unseen"] == 1
    detail = client.get(f"/questions/{q['id']}", headers=people["asker"]).json()
    assert detail["status"] == "answered" and detail["answers"][0]["author"]["badge"] == "4th yr · CSE · Amrita Vishwa Vidyapeetham, Amaravati"
    assert client.get("/inbox/count", headers=people["asker"]).json()["unseen"] == 0  # opening marks seen
    assert "First Answer" in client.get("/me", headers=people["senior"]).json()["profile"]["badges"]
    assert client.post(f"/questions/{q['id']}/answers", headers=people["asker"],
                       json={"body": "Answering my own question should not be allowed."}).status_code == 400


def test_helpful_votes_and_badges(client, db, people):
    q = ask(client, people["asker"], db)
    a = client.post(f"/questions/{q['id']}/answers", headers=people["alum"],
                    json={"body": "The OA was on HackerRank: two coding questions and networking MCQs."}).json()
    assert client.post(f"/answers/{a['id']}/helpful", headers=people["alum"]).status_code == 400  # own answer
    for who in ("asker", "peer", "senior", "senior_ece"):
        assert client.post(f"/answers/{a['id']}/helpful", headers=people[who]).json()["voted"] is True
    assert client.post(f"/answers/{a['id']}/helpful", headers=people["peer"]).json() == {"helpful_votes": 3, "voted": False}
    detail = client.get(f"/questions/{q['id']}", headers=people["asker"]).json()
    assert detail["answers"][0]["helpful_votes"] == 3 and detail["answers"][0]["voted"] is True


# --- Similar, rewrite ---

def test_similar_questions_found_before_posting(client, db, people):
    q = ask(client, people["asker"], db)
    client.post(f"/questions/{q['id']}/answers", headers=people["alum"],
                json={"body": "Expect two coding questions and some networking MCQs in the OA."})
    hits = client.post("/questions/similar", headers=people["peer"],
                       json={"title": "How hard is the Zscaler internship OA?"}).json()
    assert hits and hits[0]["question"]["id"] == q["id"] and hits[0]["top_answer"]["author"]["name"] == "Ravi Alum"
    assert client.post("/questions/similar", headers=people["peer"],
                       json={"title": "Best clubs to join in first year?"}).json() == []


def test_offline_rewrite_makes_vague_questions_specific(db, client, people):
    user = db.scalar(select(User).where(User.email == "y2@am.students.amrita.edu"))
    out = offline_rewrite(user, "how to prepare?", "", "internships", "Zscaler")
    assert out.title == "How should a 2nd-year CSE student prepare for the Zscaler internship process?" and out.changed
    clear = offline_rewrite(user, "Which electives in 5th semester help most for a security career", "", "courses", None)
    assert clear.changed is False and clear.title.endswith("?")
    r = client.post("/questions/rewrite", headers=people["asker"],
                    json={"title": "how to prepare?", "topic": "internships", "company_id": db.scalar(select(Company.id))}).json()
    assert "Zscaler" in r["title"] and r["model"] == "offline"


def test_llm_rewrite_used_when_configured(client, db, people, monkeypatch):
    from app.core.config import get_settings
    monkeypatch.setattr(get_settings(), "llm_api_key", "k")
    fake = Rewrite(title="How should a 2nd-year CSE student prepare for Zscaler's internship OA?", body="", changed=True)
    with patch("app.services.community.complete_json", return_value=fake):
        r = client.post("/questions/rewrite", headers=people["asker"], json={"title": "how to prepare?"}).json()
    assert r["title"] == fake.title


# --- Feed filters & knowledge base ---

def test_feed_filters(client, db, people):
    ask(client, people["asker"], db, target_who="alumni")
    other = client.post("/questions", headers=people["asker"], json={
        "title": "Which clubs are worth joining in 2nd year at Amaravati?", "topic": "clubs"}).json()
    client.post(f"/questions/{other['id']}/answers", headers=people["senior"],
                json={"body": "Join the coding club and one tech-fest team; both help a lot."})
    assert client.get("/questions").json()["total"] == 2
    assert client.get("/questions", params={"who": "alumni"}).json()["total"] == 1
    assert client.get("/questions", params={"topic": "clubs"}).json()["items"][0]["id"] == other["id"]
    assert client.get("/questions", params={"company": "zscaler"}).json()["total"] == 1
    assert client.get("/questions", params={"status": "open"}).json()["total"] == 1
    assert client.get("/questions", params={"answered_by": "students"}).json()["total"] == 1
    assert client.get("/questions", params={"answered_by": "alumni"}).json()["total"] == 0
    assert client.get("/questions", params={"q": "clubs"}).json()["total"] == 1


def test_rag_search_cites_only_stored_answers_and_respects_filters(client, db, people):
    q = ask(client, people["asker"], db)
    client.post(f"/questions/{q['id']}/answers", headers=people["alum"],
                json={"body": "The Zscaler OA had two DSA questions on graphs and DP, plus networking MCQs."})
    client.post(f"/questions/{q['id']}/answers", headers=people["senior"],
                json={"body": "For the Zscaler OA I practised LeetCode mediums for a month."})
    res = client.post("/community/search", json={"query": "What did people say about the Zscaler OA?"}).json()
    assert res["found"] and res["citations"] and "[1]" in res["answer"]
    alumni_only = client.post("/community/search", json={"query": "Zscaler OA", "answered_by": "alumni"}).json()
    assert all(c["author"].startswith("Alumni") for c in alumni_only["citations"])
    none = client.post("/community/search", json={"query": "hostel mess food timings"}).json()
    assert none == {"found": False, "answer": None, "citations": [], "model": "none",
                    "message": "No one has answered this yet."}


def test_rag_llm_answer_must_cite(client, db, people, monkeypatch):
    from app.core.config import get_settings
    q = ask(client, people["asker"], db)
    client.post(f"/questions/{q['id']}/answers", headers=people["alum"],
                json={"body": "The Zscaler OA had two DSA questions and networking MCQs."})
    monkeypatch.setattr(get_settings(), "llm_api_key", "k")
    good = RagOut(answerable=True, answer="An alumnus said it had two DSA questions [1].", cited=[1])
    with patch("app.services.community.complete_json", return_value=good):
        assert client.post("/community/search", json={"query": "Zscaler OA"}).json()["answer"] == good.answer
    uncited = RagOut(answerable=True, answer="It is easy.", cited=[])
    with patch("app.services.community.complete_json", return_value=uncited):
        out = client.post("/community/search", json={"query": "Zscaler OA"}).json()
    assert out["model"] == "extractive" and "[1]" in out["answer"]  # uncited LLM text is never shown
    with patch("app.services.community.complete_json", return_value=RagOut(answerable=False)):
        assert client.post("/community/search", json={"query": "Zscaler OA"}).json()["found"] is False


# --- Moderation ---

def test_reports_auto_hide_and_admin_review(client, db, people):
    q = ask(client, people["asker"], db)
    a = client.post(f"/questions/{q['id']}/answers", headers=people["senior"],
                    json={"body": "Here are the exact OA questions they asked us last year..."}).json()
    r = client.post("/reports", headers=people["peer"], json={"target_type": "answer", "target_id": a["id"], "reason": "nda"})
    assert r.json()["hidden"] is True
    assert client.get(f"/questions/{q['id']}").json()["answers"] == []
    admin = {"X-Admin-Token": "test-admin"}
    queue = client.get("/admin/reports", headers=admin).json()
    assert queue[0]["target_id"] == a["id"] and queue[0]["reasons"] == ["nda"]
    client.post(f"/admin/reports/answer/{a['id']}", headers=admin, json={"action": "keep"})
    assert len(client.get(f"/questions/{q['id']}").json()["answers"]) == 1
    # Spam needs several distinct reporters before auto-hiding.
    for who in ("peer", "alum"):
        client.post("/reports", headers=people[who], json={"target_type": "question", "target_id": q["id"], "reason": "spam"})
    assert client.get(f"/questions/{q['id']}").status_code == 200
    client.post("/reports", headers=people["senior_ece"], json={"target_type": "question", "target_id": q["id"], "reason": "spam"})
    assert client.get(f"/questions/{q['id']}").status_code == 404


# --- Telegram ---

def test_telegram_notifications_and_reply(client, db, people):
    bot = {"X-Bot-Token": "test-bot"}
    code = client.post("/me/telegram-code", headers=people["senior"]).json()["code"]
    client.post("/bot/link", headers=bot, json={"chat_id": "900", "code": code})
    q = ask(client, people["asker"], db, target_who="seniors")
    pending = client.get("/bot/notifications", headers=bot).json()
    assert [(p["chat_id"], p["question_id"], p["kind"]) for p in pending] == [("900", q["id"], "question")]
    client.post(f"/bot/notifications/{pending[0]['id']}/sent", headers=bot)
    assert client.get("/bot/notifications", headers=bot).json() == []
    r = client.post("/bot/answers", headers=bot, json={"chat_id": "900", "question_id": q["id"],
                                                        "body": "Practise graphs and DP; the OA is 90 minutes."})
    assert r.status_code == 200
    detail = client.get(f"/questions/{q['id']}").json()
    assert detail["answers"][0]["via"] == "telegram"
    assert client.post("/bot/answers", headers=bot, json={"chat_id": "999", "question_id": q["id"],
                                                          "body": "Not linked so this must fail."}).status_code == 403


def test_can_answer_never_includes_asker(db, client, people):
    q = ask(client, people["asker"], db)
    from app.models import Question
    question = db.get(Question, q["id"])
    asker = db.scalar(select(User).where(User.email == "y2@am.students.amrita.edu"))
    assert not can_answer(asker, question)


# --- Open to every college ---

def test_other_college_members_are_asked_unless_limited(client, db, people):
    vit = make_user(client, db, "vit3@gmail.com", "Vit Three", college="VIT Vellore", year=3, branch="CSE")
    q = ask(client, people["asker"], db, target_who="seniors")
    assert "Vit Three" in recipients(db, q["id"])                       # open by default
    assert q["college"]["name"] == "Amrita Vishwa Vidyapeetham"
    own = ask(client, people["asker"], db, target_who="seniors", target_college_only=True)
    assert "Vit Three" not in recipients(db, own["id"]) and "Senior Four" in recipients(db, own["id"])
    assert own["target_text"] == "Seniors from Amrita Vishwa Vidyapeetham"
    # The other college's student sees and can answer the open question.
    assert [x["id"] for x in client.get("/inbox", headers=vit).json()["to_answer"]] == [q["id"]]
    r = client.post(f"/questions/{q['id']}/answers", headers=vit,
                    json={"body": "At VIT we practised graphs and DP for a month before the OA."})
    assert r.status_code == 201 and "VIT Vellore" in r.json()["author"]["badge"]


def test_feed_and_search_filter_by_college(client, db, people):
    vit = make_user(client, db, "vit2@gmail.com", "Vit Two", college="VIT Vellore", year=2, branch="CSE")
    ask(client, people["asker"], db)
    vq = client.post("/questions", headers=vit, json={"title": "Which clubs at VIT are good for hackathons?",
                                                      "topic": "clubs"}).json()
    assert client.get("/questions").json()["total"] == 2
    assert [q["id"] for q in client.get("/questions", params={"college": vq["college"]["id"]}).json()["items"]] == [vq["id"]]
    client.post(f"/questions/{vq['id']}/answers", headers=people["senior"],
                json={"body": "Join the coding club, they form hackathon teams every semester."})
    everywhere = client.post("/community/search", json={"query": "clubs for hackathons"}).json()
    assert everywhere["found"]
    only_amrita = client.post("/community/search", json={"query": "clubs for hackathons",
                                                          "college_id": db.scalar(select(College.id).where(College.name == "Amrita Vishwa Vidyapeetham"))}).json()
    assert only_amrita["found"] is False
