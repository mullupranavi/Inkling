"""Learn cards: turn a story into a 3-level explanation, one free resource, a mini task
and interview talking points. Generated once per story and cached in learn_cards.

Resource links are the riskiest part of LLM output (models invent URLs), so every link must
be on a trusted free-learning site AND answer an HTTP check; otherwise we fall back to a
search link on a trusted site, which always works.
"""
import logging
from urllib.parse import quote_plus, urlsplit

import httpx
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import LearnCard, Story
from app.services.llm import LLMError, complete_json, render_prompt

log = logging.getLogger(__name__)
LEVELS = ("beginner", "intermediate", "advanced")

TRUSTED_SITES = [
    "developer.mozilla.org", "docs.python.org", "freecodecamp.org", "geeksforgeeks.org", "youtube.com",
    "roadmap.sh", "en.wikipedia.org", "kubernetes.io", "docs.docker.com", "learn.microsoft.com",
    "cloud.google.com", "developers.google.com", "docs.aws.amazon.com", "aws.amazon.com", "github.com",
    "git-scm.com", "owasp.org", "kaggle.com", "huggingface.co", "pytorch.org", "tensorflow.org", "react.dev",
    "nextjs.org", "web.dev", "postgresql.org", "cs50.harvard.edu", "khanacademy.org", "neetcode.io",
    "opensource.guide", "ycombinator.com", "nptel.ac.in", "course.fast.ai", "docs.github.com",
]


# --- Schemas ----------------------------------------------------------------------------

class Resource(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    url: str = Field(max_length=600)
    type: str = "article"

    @field_validator("type")
    @classmethod
    def _type(cls, v: str) -> str:
        return v if v in {"docs", "video", "article", "course"} else "article"


class Levels(BaseModel):
    beginner: str = Field(min_length=40, max_length=1200)
    intermediate: str = Field(min_length=40, max_length=1200)
    advanced: str = Field(min_length=40, max_length=1200)


class LearnCardLLM(BaseModel):
    concept: str = Field(min_length=2, max_length=120)
    levels: Levels
    resource: Resource
    task: str = Field(min_length=20, max_length=800)
    task_minutes: int = Field(10, ge=5, le=15)
    interview_points: list[str] = Field(min_length=2, max_length=3)


# --- Resource link safety -----------------------------------------------------------------

def is_trusted(url: str, extra_hosts: tuple[str, ...] = ()) -> bool:
    parts = urlsplit(url)
    host = (parts.hostname or "").lower().removeprefix("www.")
    return parts.scheme == "https" and any(host == h or host.endswith("." + h) for h in (*TRUSTED_SITES, *extra_hosts))


def link_works(url: str) -> bool:
    try:
        r = httpx.get(url, follow_redirects=True, timeout=8, headers={"User-Agent": "Inkling link check"})
        return r.status_code < 400
    except httpx.HTTPError:
        return False


def search_fallback(concept: str) -> Resource:
    return Resource(title=f"Videos explaining {concept}",
                    url=f"https://www.youtube.com/results?search_query={quote_plus(concept + ' explained')}",
                    type="video")


def safe_resource(res: Resource, concept: str, story_url: str) -> Resource:
    story_host = (urlsplit(story_url).hostname or "").removeprefix("www.")
    if is_trusted(res.url, (story_host,)) and (not get_settings().verify_resource_links or link_works(res.url)):
        return res
    log.info("Replacing untrusted/broken resource link %s", res.url)
    return search_fallback(concept)


# --- Offline cards (no LLM key): honest, topic-level cards ------------------------------------

OFFLINE: dict[str, dict] = {
    "AI/ML": dict(
        concept="How language models work",
        levels=("A language model is autocomplete trained on a huge amount of text. Given some words, it predicts the "
                "most likely next word, again and again. It doesn't look facts up; it reproduces patterns it saw, "
                "which is why it can sound confident and still be wrong.",
                "Text is split into tokens and turned into vectors. A transformer uses attention to weigh how much "
                "each token should influence the next prediction. Training adjusts billions of weights to reduce "
                "prediction error; inference just runs that function forward, which is why GPUs and memory matter.",
                "The trade-offs are size versus cost and latency: quantisation and smaller models cut memory but "
                "lose accuracy; retrieval (RAG) grounds answers in your data; fine-tuning changes style more than "
                "knowledge. Evaluation is the hard part: benchmarks leak, so test on your own task."),
        resource=Resource(title="Kaggle Learn: free hands-on ML courses", url="https://www.kaggle.com/learn", type="course"),
        task="Open a free Kaggle notebook, load a small sentiment dataset and train a logistic-regression baseline. "
             "Write down its accuracy; that number is the bar any fancy model must beat.",
        points=["Explain the difference between training and inference, and why inference cost matters in products.",
                "Say when you'd pick retrieval (RAG) over fine-tuning: fresh or private facts versus changing behaviour.",
                "Mention how you'd evaluate a model on your own task instead of trusting a leaderboard."]),
    "Web Dev": dict(
        concept="How a web page gets to your screen",
        levels=("When you open a site, your browser asks a server for files (HTML, CSS, JavaScript), then builds the "
                "page from them. HTML is the structure, CSS the looks, JavaScript the behaviour.",
                "The browser resolves DNS, opens a TCP/TLS connection, sends an HTTP request, parses HTML into the "
                "DOM, applies CSS, runs JS and paints. Rendering on the server sends ready HTML; rendering on the "
                "client sends JS that builds it, trading first-load speed for interactivity.",
                "Performance is about the critical path: fewer round-trips, smaller JS, caching and streaming HTML. "
                "Frameworks differ mostly in where rendering and data fetching happen. Accessibility and "
                "progressive enhancement keep pages usable when JS fails."),
        resource=Resource(title="MDN: Learn web development", url="https://developer.mozilla.org/en-US/docs/Learn", type="docs"),
        task="Open any site, press F12, go to the Network tab and reload. Note the slowest request and the total "
             "JavaScript size, then guess one change that would make the page load faster.",
        points=["Walk through what happens when you type a URL and press Enter.",
                "Compare server-side and client-side rendering with one trade-off each.",
                "Name two ways to make a page load faster and how you'd measure the gain."]),
    "DSA & Interviews": dict(
        concept="Recognising problem patterns",
        levels=("Most coding questions are variations of a few patterns: two pointers, sliding window, hashing, BFS/DFS, "
                "binary search and dynamic programming. Learning to spot the pattern matters more than memorising answers.",
                "Ask what the input looks like (sorted? a graph? intervals?) and what's asked (count, min/max, "
                "existence). Sorted plus pair → two pointers; contiguous subarray → sliding window; shortest path in "
                "unweighted graph → BFS; overlapping subproblems → DP.",
                "Interviewers grade the process: clarify constraints, state a brute force, improve it with a named "
                "pattern, prove complexity and test edge cases aloud. Practise explaining trade-offs, not just coding."),
        resource=Resource(title="NeetCode roadmap of interview patterns", url="https://neetcode.io/roadmap", type="course"),
        task="Solve one 'easy' two-pointer problem in 10 minutes. Afterwards, write one line on how you knew it was "
             "a two-pointer problem.",
        points=["State the brute force first, then improve it, naming the pattern you used.",
                "Always give time and space complexity and one edge case you tested.",
                "Talk while you code: interviewers grade reasoning as much as the answer."]),
    "Careers & Hiring": dict(
        concept="Reading hiring signals",
        levels=("Hiring news tells you which skills companies are paying for right now. If many posts mention a "
                "skill, it's worth adding a project that shows it.",
                "Job descriptions list must-haves and nice-to-haves. Match two or three must-haves with projects you can "
                "explain end to end; recruiters scan for proof (a link, a number) more than course names.",
                "Look past headlines: layoffs in one team can coexist with hiring in another. Track the roles, not the "
                "company mood, and keep a list of target companies with their interview formats."),
        resource=Resource(title="roadmap.sh: role-based learning roadmaps", url="https://roadmap.sh", type="course"),
        task="Pick one internship posting you'd apply to. Copy its top three requirements and write which project of "
             "yours proves each one, or what you'd build in a weekend to prove it.",
        points=["Connect one of your projects to a requirement in the job description, with a measurable result.",
                "Show you understand what the team builds and why your skills fit it.",
                "Ask a thoughtful question about how the team measures success."]),
    "Open Source": dict(
        concept="Contributing to open source",
        levels=("Open-source projects share their code publicly so anyone can use and improve it. Contributing means "
                "suggesting a change (a pull request) that maintainers review.",
                "Start with issues labelled 'good first issue'. Fork, create a branch, make a small focused change "
                "with tests, and open a pull request that explains what and why. Read CONTRIBUTING.md first.",
                "Good contributions are small, tested and discussed before big changes. Licences decide how code can "
                "be reused. Maintainer time is the scarce resource, so clear issues and reproducible bugs are valuable."),
        resource=Resource(title="Open Source Guides: How to contribute", url="https://opensource.guide/how-to-contribute/", type="article"),
        task="Find a repository you use, open its issues filtered by 'good first issue', and write a two-line plan for "
             "how you'd fix one.",
        points=["Describe a pull request you made: the problem, your change and how you got it reviewed.",
                "Explain why small, well-tested changes get merged faster.",
                "Mention how reading a real codebase taught you something courses didn't."]),
    "Cloud/DevOps": dict(
        concept="Shipping software reliably",
        levels=("Cloud means renting computers from a provider instead of owning them. DevOps is the habit of "
                "automating how code gets built, tested and released so releases are boring and safe.",
                "A pipeline runs tests on every change, builds a container image and deploys it. Containers bundle an "
                "app with its dependencies; orchestrators like Kubernetes keep the right number running.",
                "Most outages come from changes, so reliability is about safe change: staged rollouts, feature "
                "flags, quick rollback, and monitoring that alerts on user impact rather than CPU graphs."),
        resource=Resource(title="Docker: Get started guide", url="https://docs.docker.com/get-started/", type="docs"),
        task="Write a Dockerfile for a tiny Python 'hello' web app, build it and run it locally. Note the image size.",
        points=["Explain what a CI/CD pipeline checks before code reaches users.",
                "Describe how you'd roll back a bad deployment quickly.",
                "Say what you'd monitor to know users are affected."]),
    "Security": dict(
        concept="Common security mistakes",
        levels=("Security is about not trusting input and not leaking secrets. Many attacks just trick software into "
                "doing something it shouldn't, like running a fake package or a crafted database query.",
                "The OWASP Top 10 lists the most common web risks: broken access control, injection, weak auth and "
                "vulnerable dependencies. Fixes are patterns: parameterised queries, least privilege, lockfiles, "
                "secrets in environment variables.",
                "Defence in depth assumes something will fail: validate input, limit blast radius, log and alert, "
                "patch quickly. Supply-chain attacks target dependencies and build systems."),
        resource=Resource(title="OWASP Top Ten", url="https://owasp.org/www-project-top-ten/", type="docs"),
        task="Run your package manager's audit command (npm audit or pip-audit) on one of your projects and fix or "
             "note the highest-severity issue.",
        points=["Name one OWASP Top 10 risk and how you prevented it in a project.",
                "Explain why secrets never go in source code.",
                "Describe how lockfiles and audits reduce supply-chain risk."]),
    "Startups": dict(
        concept="How startups grow",
        levels=("A startup is a young company trying to find a product many people want, then grow fast. Funding "
                "rounds (seed, Series A...) give it money to hire and build before it earns enough.",
                "Early on, startups test ideas quickly and measure whether users come back. Funding is usually tied to "
                "progress on users or revenue. Engineers at startups often own whole features end to end.",
                "Joining one trades stability for scope and learning speed. Look at the problem, the team, how long "
                "the money lasts and whether customers pay. Equity is valuable only if the company succeeds."),
        resource=Resource(title="Y Combinator Startup Library", url="https://www.ycombinator.com/library", type="article"),
        task="Pick a startup from today's news and write three lines: who the customer is, the problem, and one "
             "engineering challenge they likely face.",
        points=["Explain why you'd enjoy the ownership and pace of a startup role.",
                "Show you understand the company's customer and problem.",
                "Ask how the team decides what to build next."]),
}


def offline_card(story: Story) -> LearnCardLLM:
    data = OFFLINE.get(story.category or "", OFFLINE["Web Dev"])
    b, i, a = data["levels"]
    return LearnCardLLM(concept=data["concept"], levels=Levels(beginner=b, intermediate=i, advanced=a),
                        resource=data["resource"], task=data["task"], task_minutes=10,
                        interview_points=data["points"])


# --- Public API -------------------------------------------------------------------------------

def ensure_learn_cards(db: Session, story: Story) -> list[LearnCard]:
    """Return the story's 3 cards, generating and caching them on first request."""
    cards = list(db.scalars(select(LearnCard).where(LearnCard.story_id == story.id)))
    if len(cards) == len(LEVELS):
        return cards
    s = get_settings()
    result, model = None, "offline"
    if s.llm_enabled:
        excerpt = " ".join(filter(None, (it.excerpt for it in story.items[:2])))[:700]
        prompt = render_prompt("learn_card", title=story.title, category=story.category or "Tech",
                               summary=story.summary or "", excerpt=excerpt or "(none)",
                               allowed_sites=", ".join(TRUSTED_SITES[:20]))
        try:
            result, model = complete_json(prompt, LearnCardLLM), s.llm_model
            result.resource = safe_resource(result.resource, result.concept, story.url)
        except LLMError as exc:
            log.warning("Learn card failed for story %s, using offline card: %s", story.id, exc)
    if result is None:
        result = offline_card(story)

    for c in cards:  # partial leftovers from a crashed run
        db.delete(c)
    db.flush()
    new = [LearnCard(story_id=story.id, level=lvl, concept=result.concept, explanation=getattr(result.levels, lvl),
                     resource_title=result.resource.title, resource_url=result.resource.url,
                     resource_type=result.resource.type, task=result.task, task_minutes=result.task_minutes,
                     interview_points=result.interview_points, model=model) for lvl in LEVELS]
    db.add_all(new)
    db.commit()
    return new
