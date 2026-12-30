"""The fixed category list plus a keyword fallback used when no LLM is configured."""
import re

CATEGORIES = [
    "AI/ML",
    "Web Dev",
    "DSA & Interviews",
    "Careers & Hiring",
    "Open Source",
    "Cloud/DevOps",
    "Security",
    "Startups",
]

_KEYWORDS: dict[str, list[str]] = {
    "AI/ML": ["ai", "llm", "gpt", "model", "machine learning", "neural", "transformer", "diffusion",
              "pytorch", "tensorflow", "agent", "rag", "embedding", "inference", "fine-tun", "openai",
              "anthropic", "gemini", "claude", "deep learning", "dataset"],
    "Web Dev": ["javascript", "typescript", "react", "next.js", "css", "html", "frontend", "browser",
                "node", "web", "vue", "svelte", "tailwind", "api design", "http"],
    "DSA & Interviews": ["leetcode", "interview", "algorithm", "data structure", "dsa", "system design",
                         "dynamic programming", "graph", "complexity", "competitive programming", "oa "],
    "Careers & Hiring": ["hiring", "job", "layoff", "intern", "salary", "career", "resume", "placement",
                         "offer", "recruit", "fresher", "campus", "remote work", "ctc"],
    "Open Source": ["open source", "open-source", "github", "git", "release", "license", "maintainer", "fork",
                    "contributor", "repo", "rust", "linux", "foss"],
    "Cloud/DevOps": ["aws", "azure", "gcp", "kubernetes", "docker", "devops", "terraform", "ci/cd",
                     "serverless", "cloud", "outage", "postgres", "database", "sre", "observability"],
    "Security": ["security", "vulnerability", "cve", "breach", "exploit", "malware", "ransomware",
                 "zero-day", "phishing", "encryption", "auth", "privacy", "patch"],
    "Startups": ["startup", "funding", "raises", "series a", "seed", "founder", "yc ", "y combinator",
                 "acquisition", "acquires", "valuation", "ipo", "unicorn"],
}

# Words that make a story more useful to a CS student (offline relevance heuristic).
_STUDENT_SIGNALS = ["intern", "student", "beginner", "learn", "tutorial", "guide", "interview", "career",
                    "hiring", "open source", "free", "course", "roadmap", "fresher", "placement", "leetcode",
                    "how to", "explained", "introduction", "release", "launch"]


def _hits(text: str, words: list[str]) -> int:
    t = f" {text.lower()} "
    return sum(1 for w in words if re.search(rf"(?<![a-z]){re.escape(w)}", t))


def guess_category(text: str) -> str:
    scores = {cat: _hits(text, kws) for cat, kws in _KEYWORDS.items()}
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else "Open Source" if "github.com" in text else "Web Dev"


def guess_relevance(text: str) -> float:
    """0..10 heuristic: base 4, +1 per student signal, +1 if it fits any category."""
    base = 4.0 + min(4, _hits(text, _STUDENT_SIGNALS))
    if any(_hits(text, kws) for kws in _KEYWORDS.values()):
        base += 1
    return min(10.0, base)
