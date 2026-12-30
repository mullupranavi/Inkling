from datetime import date, timedelta

import pytest
from sqlalchemy import func, select

from app.models import Campus, College, DigestLog, User
from app.services.profile import badge_text, streak_days

STUDENT = "am.en.u4cse24001@am.students.amrita.edu"


@pytest.fixture
def college(db):
    c = College(name="Amrita Vishwa Vidyapeetham", student_email_domains="students.amrita.edu")
    c.campuses = [Campus(name="Amaravati"), Campus(name="Coimbatore")]
    db.add(c)
    db.commit()
    return c


def signup(client, email=STUDENT, type_="student", name="Pranavi", college="Amrita Vishwa Vidyapeetham"):
    r = client.post("/auth/register", json={"name": name, "email": email, "type": type_, "college": college})
    assert r.status_code == 201, r.text
    code = r.json()["dev_otp"]
    r = client.post("/auth/verify-otp", json={"email": email, "code": code})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_signup_open_to_any_college_and_email(client, college, db):
    # Any email and any college: a new college is added on the fly.
    h = signup(client, "asha@gmail.com", "student", "Asha Rao", college="  VIT   Vellore ")
    me = client.get("/me", headers=h).json()
    assert me["verified"] is True and me["college"] == "VIT Vellore"
    assert "Verified student" not in me["profile"]["badges"]  # personal email: no badge
    # Same college typed differently is reused, not duplicated.
    signup(client, "ravi@gmail.com", "student", "Ravi K", college="vit vellore")
    assert db.scalar(select(func.count(College.id)).where(College.name == "VIT Vellore")) == 1
    # A recognised college email earns the Verified student badge.
    h2 = signup(client)
    assert "Verified student" in client.get("/me", headers=h2).json()["profile"]["badges"]


def test_options_lists_colleges(client, college):
    opts = client.get("/options").json()
    amrita = next(c for c in opts["colleges"] if c["name"] == "Amrita Vishwa Vidyapeetham")
    assert {c["name"] for c in amrita["campuses"]} == {"Amaravati", "Coimbatore"}


def test_student_signup_verifies_and_onboards(client, college, db):
    h = signup(client)
    me = client.get("/me", headers=h).json()
    assert me["verified"] is True and me["onboarded"] is False
    amaravati = next(c for c in college.campuses if c.name == "Amaravati")
    r = client.put("/me", headers=h, json={"year": 3, "branch": "CSE", "campus_id": amaravati.id,
                                           "interests": ["AI/ML", "DSA & Interviews"], "digest_time": "07:30",
                                           "language": "te"})
    me = r.json()
    assert r.status_code == 200 and me["onboarded"] is True
    assert me["badge"] == "3rd yr · CSE · Amrita Vishwa Vidyapeetham, Amaravati"
    assert me["interests"] == ["AI/ML", "DSA & Interviews"]
    # Changing interests again replaces them cleanly.
    me = client.put("/me", headers=h, json={"interests": ["AI/ML"]}).json()
    assert me["interests"] == ["AI/ML"]


def test_wrong_otp_counts_attempts_and_duplicate_signup_blocked(client, college):
    client.post("/auth/register", json={"name": "Bala", "email": STUDENT, "type": "student", "college": "Amrita Vishwa Vidyapeetham"})
    r = client.post("/auth/verify-otp", json={"email": STUDENT, "code": "000000"})
    # (a real code is random; 000000 is wrong with probability 999999/1000000)
    assert r.status_code == 400 and "tries left" in r.json()["detail"]
    assert client.post("/auth/register", json={"name": "Bala", "email": STUDENT, "type": "student", "college": "Amrita Vishwa Vidyapeetham"}).status_code == 409


def test_resend_cooldown(client, college):
    signup(client)
    assert client.post("/auth/login", json={"email": STUDENT}).status_code == 200
    assert client.post("/auth/login", json={"email": STUDENT}).status_code == 429


def test_login_unknown_email(client, college):
    assert client.post("/auth/login", json={"email": "x@students.amrita.edu"}).status_code == 404


def test_me_requires_auth(client, college):
    assert client.get("/me").status_code == 401
    assert client.get("/me", headers={"Authorization": "Bearer junk"}).status_code == 401


def test_invalid_profile_values_rejected(client, college):
    h = signup(client)
    assert client.put("/me", headers=h, json={"branch": "Astrology"}).status_code == 422
    assert client.put("/me", headers=h, json={"digest_time": "25:00"}).status_code == 422
    assert client.put("/me", headers=h, json={"interests": ["Gossip"]}).status_code == 422
    assert client.put("/me", headers=h, json={"campus_id": 999}).status_code == 422


def test_alumni_work_email_verification(client, college):
    h = signup(client, "ravi@gmail.com", "alumni", "Ravi")
    me = client.put("/me", headers=h, json={"graduation_year": 2025, "company": "Zscaler", "branch": "CSE",
                                            "interests": ["Security"]}).json()
    assert me["verification_status"] is None and me["badge"] == "Alumni 2025 · Amrita Vishwa Vidyapeetham · Zscaler"
    bad = client.post("/me/verify-alumni", headers=h, json={"method": "work_email", "work_email": "ravi@gmail.com"})
    assert bad.status_code == 422
    r = client.post("/me/verify-alumni", headers=h, json={"method": "work_email", "work_email": "ravi@zscaler.com"})
    code = r.json()["dev_otp"]
    me = client.post("/me/verify-alumni/confirm", headers=h,
                     json={"work_email": "ravi@zscaler.com", "code": code}).json()
    assert "Verified alumni" in me["profile"]["badges"] and me["verification_status"] == "approved"


def test_alumni_linkedin_admin_approval(client, college, db):
    h = signup(client, "meera@gmail.com", "alumni", "Meera")
    assert client.post("/me/verify-alumni", headers=h,
                       json={"method": "linkedin", "linkedin_url": "not-a-link"}).status_code == 422
    r = client.post("/me/verify-alumni", headers=h,
                    json={"method": "linkedin", "linkedin_url": "https://www.linkedin.com/in/meera-k"})
    assert r.json()["status"] == "pending"
    assert client.get("/me", headers=h).json()["verification_status"] == "pending"

    admin_h = signup(client, "admin@students.amrita.edu", "student", "Admin")
    assert client.get("/admin/verifications", headers=admin_h).status_code == 403
    db.scalar(select(User).where(User.email == "admin@students.amrita.edu")).role = "admin"
    db.commit()
    queue = client.get("/admin/verifications", headers=admin_h).json()
    assert len(queue) == 1 and queue[0]["user"]["name"] == "Meera"
    client.post(f"/admin/verifications/{queue[0]['id']}", headers=admin_h, json={"action": "approve"})
    assert "Verified alumni" in client.get("/me", headers=h).json()["profile"]["badges"]


def test_badge_text_formats():
    from app.models import UserProfile
    u = User(name="x", email="x@y.z", college_id=1)
    u.profile = UserProfile(type="student", year=1, branch="ECE")
    assert badge_text(u, "Chennai") == "1st yr · ECE · Chennai"
    assert badge_text(u, "Chennai", "Amrita") == "1st yr · ECE · Amrita, Chennai"
    u.profile = UserProfile(type="alumni", graduation_year=2025, company="Zscaler")
    assert badge_text(u, None, "IIT Madras") == "Alumni 2025 · IIT Madras · Zscaler"


def test_typed_campus_name_is_added_to_college(client, college, db):
    h = signup(client, "n@gmail.com", "student", "New Student", college="Vasavi College of Engineering")
    me = client.put("/me", headers=h, json={"year": 2, "branch": "CSE", "campus_name": "Hyderabad",
                                           "interests": ["AI/ML"]}).json()
    assert me["profile"]["campus"] == "Hyderabad" and me["onboarded"] is True
    assert me["badge"] == "2nd yr · CSE · Vasavi College of Engineering, Hyderabad"


def test_streaks(db, client, college):
    signup(client)
    uid = db.scalar(select(User.id))
    today = date(2026, 12, 11)
    for d in [0, 1, 2, 5, 6]:
        db.add(DigestLog(user_id=uid, date=today - timedelta(days=d)))
    db.commit()
    assert streak_days(db, uid, today) == (3, 3)
    assert streak_days(db, uid, today + timedelta(days=1)) == (3, 3)  # still alive until tomorrow ends
    assert streak_days(db, uid, today + timedelta(days=2))[0] == 0


def test_cookie_auth_works(client, college):
    h = signup(client)
    token = h["Authorization"].split()[1]
    client.cookies.set("cp_token", token)
    assert client.get("/me").status_code == 200
