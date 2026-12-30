"""Seed the pilot college, campuses and default news sources.

    python -m app.seed            # college + campuses + sources (idempotent)
    python -m app.seed --demo     # also runs the pipeline on built-in SAMPLE items,
                                  # for trying the UI without network access or API keys

Sample items point at example.com and are clearly fictional; never use --demo in production.
"""
import argparse
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.core.config import get_settings
from app.core.db import SessionLocal
from app.core.logging import setup_logging
from app.models import Campus, College, Company, Source
from app.services.companies import slugify
from app.services.fetchers import FetchedItem
from app.services.pipeline import run_pipeline

# Suggestions shown when students type their college at sign-up (anyone can type a new one).
KNOWN_COLLEGES = [
    "Amrita Vishwa Vidyapeetham", "Anna University", "Andhra University", "BITS Pilani", "Delhi Technological University",
    "GITAM University", "IIIT Hyderabad", "IIT Bombay", "IIT Delhi", "IIT Hyderabad", "IIT Kanpur", "IIT Kharagpur",
    "IIT Madras", "JNTU Hyderabad", "JNTU Kakinada", "KL University", "Manipal Institute of Technology",
    "NIT Calicut", "NIT Trichy", "NIT Warangal", "PES University", "SRM Institute of Science and Technology",
    "Thapar Institute of Engineering and Technology", "VIT Vellore", "VIT-AP University", "Vasavi College of Engineering",
]

CAMPUSES = ["Amritapuri", "Bengaluru", "Chennai", "Coimbatore", "Amaravati", "Kochi", "Mysuru"]

# (name, type, url, credibility 0..1). Admins can edit/disable these later.
DEFAULT_SOURCES = [
    ("Hacker News", "hn", "topstories", 0.85),
    ("r/programming", "reddit", "programming", 0.65),
    ("r/MachineLearning", "reddit", "MachineLearning", 0.75),
    ("r/cscareerquestions", "reddit", "cscareerquestions", 0.6),
    ("r/developersIndia", "reddit", "developersIndia", 0.65),
    ("r/webdev", "reddit", "webdev", 0.6),
    ("GitHub Trending", "github", "trending", 0.7),
    ("The GitHub Blog", "rss", "https://github.blog/feed/", 0.85),
    ("Cloudflare Blog", "rss", "https://blog.cloudflare.com/rss/", 0.85),
    ("Stack Overflow Blog", "rss", "https://stackoverflow.blog/feed/", 0.8),
    ("freeCodeCamp", "rss", "https://www.freecodecamp.org/news/rss/", 0.75),
    ("DEV Community", "rss", "https://dev.to/feed", 0.55),
    ("The Hacker News (security)", "rss", "https://feeds.feedburner.com/TheHackersNews", 0.75),
    ("Inc42", "rss", "https://inc42.com/feed/", 0.7),
    ("Analytics India Magazine", "rss", "https://analyticsindiamag.com/feed/", 0.65),
]


# (name, short description, aliases). Matching is case-sensitive on name + aliases. Admins can add more.
DEFAULT_COMPANIES = [
    ("Accenture", "IT services and consulting.", []),
    ("Adobe", "Creative, document and marketing software.", []),
    ("Amazon", "E-commerce and cloud (AWS).", ["AWS", "Amazon Web Services"]),
    ("Apple", "Consumer hardware and software.", []),
    ("Atlassian", "Team collaboration software (Jira, Confluence).", []),
    ("Capgemini", "IT services and consulting.", []),
    ("Cisco", "Networking and security.", []),
    ("Cognizant", "IT services and consulting.", []),
    ("Deloitte", "Consulting, audit and technology services.", []),
    ("Flipkart", "Indian e-commerce.", []),
    ("Freshworks", "Customer-service and CRM software.", []),
    ("Goldman Sachs", "Investment bank with large engineering teams.", []),
    ("Google", "Search, ads, Android and cloud.", ["Alphabet", "Google Cloud", "DeepMind"]),
    ("HCLTech", "IT services and engineering.", ["HCL Technologies"]),
    ("IBM", "Enterprise software, consulting and research.", []),
    ("Infosys", "IT services and consulting.", []),
    ("Intel", "Semiconductors.", []),
    ("JPMorgan", "Banking with large technology teams.", ["JPMorgan Chase", "J.P. Morgan", "JP Morgan"]),
    ("Juspay", "Payments infrastructure.", []),
    ("Meta", "Social apps (Facebook, Instagram, WhatsApp).", ["Facebook"]),
    ("Microsoft", "Software, cloud (Azure) and AI.", ["Azure"]),
    ("Nvidia", "GPUs and AI computing.", ["NVIDIA"]),
    ("Oracle", "Databases and cloud.", []),
    ("PhonePe", "Digital payments.", []),
    ("Qualcomm", "Mobile chips and wireless technology.", []),
    ("Razorpay", "Payments for businesses.", []),
    ("Salesforce", "CRM and enterprise cloud software.", []),
    ("Samsung", "Electronics; R&D centres in India.", ["Samsung R&D"]),
    ("Swiggy", "Food and grocery delivery.", []),
    ("TCS", "IT services and consulting.", ["Tata Consultancy Services"]),
    ("Texas Instruments", "Analog and embedded chips.", []),
    ("Uber", "Ride-hailing and delivery.", []),
    ("Walmart", "Retail; Walmart Global Tech has large India teams.", ["Walmart Global Tech"]),
    ("Wipro", "IT services and consulting.", []),
    ("Zoho", "Business software, built in India.", []),
    ("Zscaler", "Cloud security.", []),
]


def seed_base() -> None:
    s = get_settings()
    with SessionLocal() as db:
        college = db.scalar(select(College).where(College.name == s.pilot_college_name))
        if not college:
            college = College(name=s.pilot_college_name)
            db.add(college)
            db.flush()
        if not college.student_email_domains:
            college.student_email_domains = s.pilot_student_email_domains
        have_colleges = {n.lower() for n in db.scalars(select(College.name))}
        for name in KNOWN_COLLEGES:
            if name.lower() not in have_colleges:
                db.add(College(name=name, student_email_domains=""))
        have = {c.name for c in college.campuses}
        for name in CAMPUSES:
            if name not in have:
                db.add(Campus(college_id=college.id, name=name))
        have_src = set(db.scalars(select(Source.name)))
        for name, typ, url, cred in DEFAULT_SOURCES:
            if name not in have_src:
                db.add(Source(name=name, type=typ, url=url, credibility_score=cred))
        have_co = set(db.scalars(select(Company.slug).where(Company.college_id == college.id)))
        for name, desc, aliases in DEFAULT_COMPANIES:
            if slugify(name) not in have_co:
                db.add(Company(college_id=college.id, name=name, slug=slugify(name), description=desc,
                               aliases=aliases, roadmap=[]))
        db.commit()
    print(f"Seeded {s.pilot_college_name}, {len(CAMPUSES)} campuses, {len(DEFAULT_SOURCES)} sources, "
          f"{len(DEFAULT_COMPANIES)} companies")


# --- Sample data for --demo ----------------------------------------------------------

def _ago(hours: float) -> datetime:
    return datetime.now(timezone.utc) - timedelta(hours=hours)


# source name -> items. Several stories appear on two sources on purpose, to exercise dedup.
SAMPLE: dict[str, list[FetchedItem]] = {
    "Hacker News": [
        FetchedItem("Show HN: A visual guide to how Git stores commits, trees and blobs",
                    "https://example.com/sample/git-internals-visual-guide", score=612, comments=141,
                    excerpt="An interactive walkthrough of the .git folder. Each commit is a snapshot that points "
                            "to a tree; trees point to blobs. The guide animates what happens on add, commit, "
                            "branch and rebase so you can see why rebasing rewrites history.",
                    published_at=_ago(5)),
        FetchedItem("Small language models are getting good enough to run on a laptop",
                    "https://example.com/sample/small-models-laptop", score=488, comments=233,
                    excerpt="The post benchmarks several open-weight models under 8B parameters on a consumer "
                            "laptop. Quantised to 4 bits, they answer coding questions at usable speed without "
                            "a GPU. The author shares the setup and notes where the models still make mistakes.",
                    published_at=_ago(9)),
        FetchedItem("Why your Postgres query is slow: reading EXPLAIN ANALYZE step by step",
                    "https://example.com/sample/postgres-explain", score=301, comments=77,
                    excerpt="A practical tutorial that takes one slow query and fixes it. It explains sequential "
                            "scans, index scans and nested loops, then shows how one composite index cut the "
                            "query time from seconds to milliseconds.",
                    published_at=_ago(14)),
        FetchedItem("A post-mortem of a 40-minute outage caused by one config typo",
                    "https://example.com/sample/config-typo-postmortem", score=255, comments=96,
                    excerpt="An engineering team describes how a malformed config file passed review, was "
                            "rolled out to every region at once, and took the service down. Their fixes: "
                            "config validation in CI and staged rollouts.",
                    published_at=_ago(20)),
    ],
    "r/programming": [
        FetchedItem("Visual guide to Git internals (commits, trees, blobs) explained with animations",
                    "https://example.com/sample/git-internals-visual-guide?utm_source=reddit", score=1840,
                    comments=212, excerpt="Animated explanation of how Git stores commits, trees and blobs.",
                    published_at=_ago(4)),
        FetchedItem("The hidden cost of microservices for small teams",
                    "https://example.com/sample/microservices-small-teams", score=920, comments=388,
                    excerpt="An essay arguing that teams under ten engineers often move faster with a modular "
                            "monolith. It lists the operational work microservices add: tracing, deployments, "
                            "network failures and data consistency.",
                    published_at=_ago(16)),
    ],
    "r/MachineLearning": [
        FetchedItem("[D] Small LLMs running locally on laptops: benchmarks and setup",
                    "https://example.com/sample/small-models-laptop-discussion", score=740, comments=164,
                    excerpt="Discussion of benchmarks for small open-weight language models running on laptops "
                            "with 4-bit quantisation, including setup tips and failure cases.",
                    published_at=_ago(7)),
        FetchedItem("[P] I trained a tiny transformer from scratch to learn how attention works",
                    "https://example.com/sample/tiny-transformer", score=530, comments=58,
                    excerpt="A student project that builds a character-level transformer in about 300 lines of "
                            "Python. The write-up explains attention, positional encoding and training loss "
                            "curves, with a notebook you can run on a free GPU.",
                    published_at=_ago(11)),
    ],
    "r/cscareerquestions": [
        FetchedItem("What interviewers actually look for in a system design round as a new grad",
                    "https://example.com/sample/new-grad-system-design", score=1210, comments=402,
                    excerpt="Several interviewers share what they expect from freshers: clarify requirements, "
                            "draw a simple design first, talk about trade-offs and estimate load. They say "
                            "memorised architectures without reasoning are the most common mistake.",
                    published_at=_ago(10)),
    ],
    "r/developersIndia": [
        FetchedItem("Summer internship season: how I prepared for online assessments in 8 weeks",
                    "https://example.com/sample/internship-oa-prep", score=870, comments=190,
                    excerpt="A third-year student shares a weekly plan: arrays and strings first, then graphs and "
                            "DP, timed mock tests on weekends and reviewing every wrong answer. Includes the "
                            "free resources used and mistakes to avoid.",
                    published_at=_ago(6)),
        FetchedItem("Indian startups are hiring more freshers for backend roles, says hiring thread",
                    "https://example.com/sample/startup-fresher-hiring", score=640, comments=275,
                    excerpt="A community thread collecting recent openings. Many posts mention backend roles with "
                            "Python, Go or Java, and recruiters say they value projects and GitHub activity "
                            "over college tier.",
                    published_at=_ago(18)),
    ],
    "r/webdev": [
        FetchedItem("CSS container queries finally clicked for me: a practical guide",
                    "https://example.com/sample/container-queries", score=760, comments=101,
                    excerpt="Container queries let a component change its layout based on the size of its "
                            "parent, not the whole screen. The guide rebuilds a card component three ways and "
                            "shows browser support.",
                    published_at=_ago(13)),
    ],
    "GitHub Trending": [
        FetchedItem("sample-org/interview-patterns: Curated coding interview patterns with solutions",
                    "https://example.com/sample/github/interview-patterns", score=4200, comments=380,
                    excerpt="A repository grouping interview problems by pattern: two pointers, sliding window, "
                            "BFS/DFS, binary search on answer and DP. Each pattern has a template in Python, "
                            "Java and C++. Language: Python.",
                    published_at=_ago(30)),
        FetchedItem("sample-org/tiny-rag: A minimal retrieval-augmented generation starter",
                    "https://example.com/sample/github/tiny-rag", score=2900, comments=210,
                    excerpt="A small, readable RAG starter: chunk documents, embed them, store vectors in "
                            "Postgres with pgvector and answer questions with citations. Language: Python.",
                    published_at=_ago(26)),
    ],
    "The Hacker News (security)": [
        FetchedItem("Malicious packages found impersonating popular npm libraries",
                    "https://example.com/sample/npm-typosquatting",
                    excerpt="Researchers found packages with names one letter off from popular libraries. Once "
                            "installed they tried to read environment variables and send them to a remote "
                            "server. Developers are advised to check package names and use lockfiles.",
                    published_at=_ago(8)),
    ],
    "freeCodeCamp": [
        FetchedItem("Learn Docker by containerising a Flask app: a beginner's handbook",
                    "https://example.com/sample/docker-flask-handbook",
                    excerpt="A step-by-step handbook that writes a Dockerfile for a small Flask app, explains "
                            "layers and caching, and adds a Postgres service with docker-compose.",
                    published_at=_ago(22)),
    ],
    "Inc42": [
        FetchedItem("Bengaluru dev-tools startup raises seed round to build AI code review",
                    "https://example.com/sample/devtools-seed-round",
                    excerpt="A young developer-tools startup says it has raised a seed round to build automated "
                            "code review. The founders plan to hire backend and ML engineers, including interns.",
                    published_at=_ago(12)),
    ],
    "Analytics India Magazine": [
        FetchedItem("Acmecloud opens summer internship applications for 2027 graduates",
                    "https://example.com/sample/acmecloud-internships",
                    excerpt="Acmecloud, a fictional cloud company used in this demo, says its summer internship "
                            "applications are open for students graduating in 2027. Roles include backend, "
                            "security and data engineering.",
                    published_at=_ago(15)),
        FetchedItem("Acmecloud is hiring freshers for its new Hyderabad security team",
                    "https://example.com/sample/acmecloud-hiring",
                    excerpt="The demo company Acmecloud plans to hire freshers for a security engineering team. "
                            "The post lists networking, Linux and Python as expected skills.",
                    published_at=_ago(40)),
    ],
    "Stack Overflow Blog": [
        FetchedItem("How senior engineers read unfamiliar codebases",
                    "https://example.com/sample/reading-codebases",
                    excerpt="Engineers describe their approach: start from an entry point, run the tests, trace "
                            "one request end to end and keep notes. The post argues this skill matters more "
                            "than knowing any one framework.",
                    published_at=_ago(28)),
    ],
}


DEMO_ROADMAP = [
    {"title": "Online assessment", "detail": "Usually 2-3 DSA questions in 60-90 minutes plus MCQs on OS, "
                                             "networks and DBMS. Practise arrays, strings, graphs and DP under time."},
    {"title": "Technical interview 1", "detail": "One or two coding problems on a shared editor. Explain your "
                                                 "approach before coding and state complexity."},
    {"title": "Technical interview 2", "detail": "Projects and fundamentals: expect deep questions on one project "
                                                 "from your resume, networking basics and how the internet works."},
    {"title": "HR round", "detail": "Why this company, relocation, and a few behavioural questions."},
]


def seed_demo() -> None:
    by_name = {}
    with SessionLocal() as db:
        college = db.scalar(select(College))
        if not db.scalar(select(Company).where(Company.slug == "acmecloud")):
            db.add(Company(college_id=college.id, name="Acmecloud", slug="acmecloud", roadmap=DEMO_ROADMAP,
                           description="A fictional company that exists only in the demo data.", aliases=[]))
            db.commit()
        by_name = {s.name: s for s in db.scalars(select(Source))}
        for src in by_name.values():
            src.enabled = src.name in SAMPLE  # only sample sources take part in the demo run
        db.commit()
        run = run_pipeline(db, fetch=lambda source: SAMPLE.get(source.name, []))
        for src in by_name.values():
            src.enabled = True
        db.commit()
    print(f"Demo pipeline: {run.status}, new={run.items_new}, merged={run.duplicates_merged}, "
          f"summarized={run.stories_summarized}")


# Fictional people and Q&A so the community pages have something to show in the demo.
DEMO_PEOPLE = [
    ("Kiran (sample)", "sample.kiran@am.students.amrita.edu", "student", dict(year=4, branch="CSE", campus="Amaravati")),
    ("Meera (sample)", "sample.meera@cb.students.amrita.edu", "student", dict(year=3, branch="CSE (AI)", campus="Coimbatore")),
    ("Rahul (sample)", "sample.rahul@example.com", "alumni", dict(graduation_year=2024, branch="CSE", company="Acmecloud")),
]
DEMO_QA = [
    ("How should a 3rd-year CSE student prepare for the Acmecloud internship OA?", "internships", "acmecloud", "anyone",
     [("Rahul (sample)", "When I took it, the OA was two DSA questions in 90 minutes (one graph, one DP) plus networking "
                         "MCQs. Do timed LeetCode mediums for a month and revise TCP/IP basics.", 4),
      ("Kiran (sample)", "I practised one timed contest every weekend. Reading other people's solutions afterwards "
                         "helped more than solving extra problems.", 2)]),
    ("Which 5th-semester electives are worth it for a security career?", "courses", None, "seniors",
     [("Kiran (sample)", "Take Computer Security and Cloud Computing together. The security lab assignments are the "
                         "closest thing to real work you'll do in college.", 3)]),
    ("Is it worth joining a hackathon team in 2nd year if I only know Python?", "hackathons", None, "anyone", []),
]


# Hand-written sample translations so the language switch can be tried without an AI key.
DEMO_TRANSLATIONS = {
    "Summer internship season: how I prepared for online assessments in 8 weeks": {
        "te": ("ఒక మూడో సంవత్సరం విద్యార్థి తన వారపు ప్లాన్‌ను పంచుకున్నారు: ముందుగా arrays, strings; తర్వాత graphs, DP; "
               "వీకెండ్స్‌లో timed mock tests; తప్పైన ప్రతి సమాధానాన్ని మళ్లీ సమీక్షించడం. వాడిన free resources, "
               "చేయకూడని తప్పులు కూడా ఇందులో ఉన్నాయి.",
               "Coding rounds కి, కంపెనీలు technical interviews ఎలా నిర్వహిస్తాయో అర్థం చేసుకోవడానికి నేరుగా ఉపయోగపడుతుంది."),
        "hi": ("एक तीसरे साल के छात्र ने अपना हफ़्तेवार प्लान शेयर किया है: पहले arrays और strings, फिर graphs और DP, "
               "वीकेंड पर timed mock tests, और हर गलत जवाब को दोबारा देखना। इसमें इस्तेमाल किए गए free resources और "
               "बचने वाली गलतियाँ भी हैं।",
               "Coding rounds और कंपनियाँ technical interviews कैसे लेती हैं, यह समझने के लिए सीधे काम का है।"),
    },
}


def seed_demo_translations() -> None:
    from app.models import Story, StoryTranslation

    with SessionLocal() as db:
        for title, langs in DEMO_TRANSLATIONS.items():
            story = db.scalar(select(Story).where(Story.title == title))
            if not story:
                continue
            for lang, (summary, why) in langs.items():
                if not db.get(StoryTranslation, (story.id, lang)):
                    db.add(StoryTranslation(story_id=story.id, lang=lang, summary=summary, why_it_matters=why,
                                            model="sample"))
        db.commit()


def seed_demo_community() -> None:
    from app.models import Answer, Campus, HelpfulVote, Question, User, UserProfile
    from app.services.community import answer_text, embed_one, question_text

    with SessionLocal() as db:
        college = db.scalar(select(College))
        campuses = {c.name: c.id for c in db.scalars(select(Campus))}
        people = {}
        for name, email, typ, prof in DEMO_PEOPLE:
            u = db.scalar(select(User).where(User.email == email))
            if not u:
                prof = dict(prof)
                campus = campuses.get(prof.pop("campus", ""), None)
                u = User(name=name, email=email, college_id=college.id, email_verified=True, verified=True, onboarded=True)
                badges = ["Verified alumni"] if typ == "alumni" else ["Verified student"]
                u.profile = UserProfile(type=typ, campus_id=campus, badges=badges, public_fields=["year", "branch", "campus", "company"], **prof)
                db.add(u)
                db.flush()
            people[name] = u
        if db.scalar(select(Question.id)):
            db.commit()
            return
        voters = list(people.values())
        for title, topic, company_slug, who, answers in DEMO_QA:
            company = db.scalar(select(Company).where(Company.slug == company_slug)) if company_slug else None
            asker = people["Meera (sample)"]
            model, vec = embed_one(question_text(title, ""))
            q = Question(author_id=asker.id, college_id=college.id, title=title, topic=topic,
                         company_id=company.id if company else None, target_who=who, author_year=3,
                         embedding=vec, embedding_model=model, status="answered" if answers else "open")
            db.add(q)
            db.flush()
            for author, body, votes in answers:
                m, v = embed_one(answer_text(title, body))
                a = Answer(question_id=q.id, author_id=people[author].id, body=body, embedding=v, embedding_model=m,
                           helpful_votes=0)
                db.add(a)
                db.flush()
                for voter in [p for p in voters if p.id != a.author_id][:votes]:
                    db.add(HelpfulVote(user_id=voter.id, answer_id=a.id))
                    a.helpful_votes += 1
        db.commit()
    print("Demo community: 3 sample members, 3 questions")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--demo", action="store_true", help="load fictional sample stories")
    args = parser.parse_args()
    setup_logging()
    seed_base()
    if args.demo:
        seed_demo()
        seed_demo_community()
        seed_demo_translations()
