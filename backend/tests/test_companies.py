import pytest
from sqlalchemy import select

from app.models import Campus, College, Company, Source, StoryCompany, User
from app.services.companies import build_matchers, classify_signal, slugify
from app.services.fetchers import FetchedItem
from app.services.pipeline import run_pipeline


@pytest.fixture
def world(db):
    c = College(name="Amrita Vishwa Vidyapeetham", student_email_domains="students.amrita.edu")
    c.campuses = [Campus(name="Amaravati")]
    db.add_all([c, Source(name="HN", type="hn", url="x", credibility_score=0.8)])
    db.flush()
    for name, aliases in [("Zscaler", []), ("Meta", ["Facebook"]), ("TCS", ["Tata Consultancy Services"]),
                          ("Apple", [])]:
        db.add(Company(college_id=c.id, name=name, slug=slugify(name), aliases=aliases, roadmap=[]))
    db.commit()
    items = [
        FetchedItem("Zscaler opens summer internship applications", "https://example.com/1", score=50),
        FetchedItem("Meta lays off 300 engineers", "https://example.com/2", score=40),
        FetchedItem("Meta-learning explained for beginners", "https://example.com/3", score=30),
        FetchedItem("Tata Consultancy Services hiring freshers in Chennai", "https://example.com/4", score=20),
        FetchedItem("How I make apple pie with Python", "https://example.com/5", score=10),
        FetchedItem("Cloud security trends", "https://example.com/6", score=5,
                    excerpt="Companies like Zscaler are growing their zero-trust products."),
        FetchedItem("Unrelated Rust release notes", "https://example.com/7", score=60),
        FetchedItem("CSS grid in 10 minutes", "https://example.com/8", score=55),
    ]
    run_pipeline(db, fetch=lambda s: items)
    return c


def links(db):
    return {(db.get(Company, l.company_id).name, l.signal, l.in_title) for l in db.scalars(select(StoryCompany))}


def test_matching_and_signals(db, world):
    got = links(db)
    assert ("Zscaler", "internship", True) in got
    assert ("Meta", "layoff", True) in got
    assert ("TCS", "hiring", True) in got
    assert ("Zscaler", "news", False) in got          # excerpt-only mention
    names = [n for n, _, _ in got]
    assert names.count("Meta") == 1                    # "Meta-learning" is not Meta
    assert "Apple" not in names                        # lowercase "apple" is not Apple


def test_signal_classifier():
    assert classify_signal("Company laid off staff") == "layoff"
    assert classify_signal("Summer internship 2027") == "internship"
    assert classify_signal("Placement drive for freshers") == "hiring"
    assert classify_signal("New product launch") == "news"


def test_matcher_ignores_domains():
    from app.models import Company as C
    m = build_matchers([C(id=1, name="Zscaler", aliases=[])])[0]
    assert not m.pattern.search("see zscaler.com") and not m.pattern.search("Zscaler.com/blog")


def login(client, email="s1@am.students.amrita.edu", type_="student", name="Student One", college="Amrita Vishwa Vidyapeetham"):
    code = client.post("/auth/register", json={"name": name, "email": email, "type": type_, "college": college}).json()["dev_otp"]
    token = client.post("/auth/verify-otp", json={"email": email, "code": code}).json()["token"]
    return {"Authorization": f"Bearer {token}"}


def test_company_list_and_detail(client, world):
    lst = client.get("/companies").json()
    z = next(c for c in lst if c["name"] == "Zscaler")
    assert z["news_30d"] == 2 and z["latest_signal"] == "internship" and z["following"] is False
    detail = client.get("/companies/zscaler").json()
    assert detail["signal_counts"]["internship"] == 1 and len(detail["stories"]) == 2
    assert all(any(c["slug"] == "zscaler" for c in s["companies"]) for s in detail["stories"])
    assert client.get("/companies/nope").status_code == 404
    assert client.get("/companies", params={"q": "zsc"}).json()[0]["name"] == "Zscaler"


def test_follow_boosts_digest(client, world, db):
    h = login(client)
    zid = db.scalar(select(Company.id).where(Company.slug == "zscaler"))
    anon_ids = [s["id"] for s in client.get("/digest/today").json()["stories"]]
    assert client.post(f"/companies/{zid}/follow", headers=h).json()["following"] is True
    assert client.get("/companies", headers=h).json()[0]["name"] == "Zscaler"   # followed first
    digest = client.get("/digest/today", headers=h).json()
    zs = [s for s in digest["stories"] if any(c["slug"] == "zscaler" for c in s["companies"])]
    assert zs and all(s["for_you"] for s in zs)
    assert all(c["following"] for s in zs for c in s["companies"] if c["slug"] == "zscaler")
    mine = [s["id"] for s in digest["stories"]]
    for s in zs:  # each Zscaler story is ranked at least as high as for an anonymous reader
        assert s["id"] not in anon_ids or mine.index(s["id"]) <= anon_ids.index(s["id"])
    me = client.get("/me", headers=h).json()
    assert me["followed_companies"][0]["slug"] == "zscaler"
    client.delete(f"/companies/{zid}/follow", headers=h)
    assert client.get("/me", headers=h).json()["followed_companies"] == []


def test_follow_via_onboarding_update(client, world, db):
    h = login(client)
    ids = list(db.scalars(select(Company.id).limit(2)))
    me = client.put("/me", headers=h, json={"followed_company_ids": ids + [9999]}).json()
    assert len(me["followed_companies"]) == 2
    me = client.put("/me", headers=h, json={"followed_company_ids": ids[:1]}).json()
    assert len(me["followed_companies"]) == 1


def test_roadmap_permissions(client, world, db):
    zid = db.scalar(select(Company.id).where(Company.slug == "zscaler"))
    stages = {"stages": [{"title": "Online assessment", "detail": "Two DSA questions in 90 minutes."}], "note": "2025 drive"}
    student = login(client)
    assert client.put(f"/companies/{zid}/roadmap", headers=student, json=stages).status_code == 403
    assert client.get("/companies/zscaler", headers=student).json()["can_edit_roadmap"] is False

    alum = login(client, "ravi@gmail.com", "alumni", "Ravi Kumar")
    client.put("/me", headers=alum, json={"graduation_year": 2025, "company": "zscaler", "branch": "CSE"})
    assert client.put(f"/companies/{zid}/roadmap", headers=alum, json=stages).status_code == 403  # not a verified alumnus yet
    db.scalar(select(User).where(User.email == "ravi@gmail.com")).profile.badges = ["Verified alumni"]
    db.commit()
    assert client.put(f"/companies/{zid}/roadmap", headers=alum, json=stages).status_code == 200
    page = client.get("/companies/zscaler").json()
    assert page["roadmap"][0]["title"] == "Online assessment"
    assert page["roadmap_author"]["name"] == "Ravi Kumar" and page["has_roadmap"] is True
    assert len(client.get(f"/companies/{zid}/roadmap/revisions", headers=alum).json()) == 1
    assert client.put(f"/companies/{zid}/roadmap", headers=alum, json={"stages": []}).status_code == 422


def test_admin_adds_company_and_backfills(client, world):
    payload = {"name": "Rust Foundation", "description": "Stewards Rust.", "aliases": ["Rust"]}
    assert client.post("/admin/companies", json=payload).status_code == 403
    r = client.post("/admin/companies", json=payload, headers={"X-Admin-Token": "test-admin"})
    assert r.status_code == 201 and r.json()["stories_matched"] == 1
    assert client.post("/admin/companies", json=payload, headers={"X-Admin-Token": "test-admin"}).status_code == 409
