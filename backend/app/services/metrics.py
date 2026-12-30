"""Admin metrics (spec section 13), computed from existing tables.

Daily series use the college's local day (IST). Pilot-scale: computed on request in Python.
"""
import statistics
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import (
    Answer,
    DigestLog,
    JobRun,
    Question,
    Quiz,
    QuizAttempt,
    SearchLog,
    Source,
    Story,
    User,
)


def _tz() -> ZoneInfo:
    return ZoneInfo(get_settings().timezone)


def _day(dt: datetime) -> date:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(_tz()).date()


def answer_relation(answerer: User, question: Question) -> str:
    """peers / seniors / juniors relative to the asker's year when asking; alumni; or other."""
    p = answerer.profile
    if not p:
        return "other"
    if p.type == "alumni":
        return "alumni"
    if not (p.year and question.author_year):
        return "other"
    if p.year == question.author_year:
        return "peers"
    return "seniors" if p.year > question.author_year else "juniors"


def compute_metrics(db: Session, college_id: int | None = None, days: int = 14) -> dict:
    """Metrics for one college, or for everyone when college_id is None."""
    today = datetime.now(_tz()).date()
    dates = [today - timedelta(days=i) for i in range(days - 1, -1, -1)]
    since = datetime.combine(dates[0], datetime.min.time(), tzinfo=_tz()).astimezone(timezone.utc)
    idx = {d: i for i, d in enumerate(dates)}

    def series() -> list[int]:
        return [0] * days

    # --- News engine ---
    stories, dups, fetched = series(), series(), series()
    for (created,) in db.execute(select(Story.created_at).where(Story.created_at >= since)):
        if _day(created) in idx:
            stories[idx[_day(created)]] += 1
    runs = list(db.scalars(select(JobRun).where(JobRun.started_at >= since).order_by(JobRun.id)))
    summary_secs = []
    for r in runs:
        d = _day(r.started_at)
        if d in idx:
            dups[idx[d]] += r.duplicates_merged
            fetched[idx[d]] += r.items_fetched
        if r.stories_summarized:
            summary_secs.append(r.summary_seconds / r.stories_summarized)

    # --- Readers ---
    dau = series()
    uq = select(User)
    users = list(db.scalars(uq if college_id is None else uq.where(User.college_id == college_id)))
    user_ids = {u.id for u in users}
    opens_by_user: dict[int, set[date]] = defaultdict(set)
    for uid, d in db.execute(select(DigestLog.user_id, DigestLog.date)):
        if uid in user_ids:
            opens_by_user[uid].add(d)
            if d in idx:
                dau[idx[d]] += 1
    onboarded = sum(1 for u in users if u.onboarded)

    def current_streak(ds: set[date]) -> int:
        n, d = 0, today if today in ds else today - timedelta(days=1)
        while d in ds:
            n, d = n + 1, d - timedelta(days=1)
        return n

    streaks = [current_streak(ds) for ds in opens_by_user.values()]

    # --- Community ---
    qq = select(Question).where(Question.hidden.is_(False))
    questions = list(db.scalars(qq if college_id is None else qq.where(Question.college_id == college_id)))
    q_series, a_series = series(), series()
    first_answer_hours, by_type = [], Counter()
    window_qs = [q for q in questions if _day(q.created_at) >= dates[0]]
    for q in questions:
        if _day(q.created_at) in idx:
            q_series[idx[_day(q.created_at)]] += 1
        visible = sorted((a for a in q.answers if not a.hidden), key=lambda a: a.created_at)
        for a in visible:
            if _day(a.created_at) in idx:
                a_series[idx[_day(a.created_at)]] += 1
                by_type[answer_relation(a.author, q)] += 1
        if visible and q in window_qs:
            first = visible[0].created_at - q.created_at
            first_answer_hours.append(max(0.0, first.total_seconds() / 3600))
    answered = sum(1 for q in window_qs if any(not a.hidden for a in q.answers))
    kq = select(func.count(Answer.id)).join(Question).where(Answer.hidden.is_(False), Question.hidden.is_(False))
    kb_size = db.scalar(kq if college_id is None else kq.where(Question.college_id == college_id)) or 0

    searches, found = series(), 0
    for created, ok in db.execute(select(SearchLog.created_at, SearchLog.found).where(SearchLog.created_at >= since)):
        if _day(created) in idx:
            searches[idx[_day(created)]] += 1
            found += bool(ok)

    # --- Quiz ---
    quiz_rows = []
    for quiz in db.scalars(select(Quiz).order_by(Quiz.week.desc()).limit(6)):
        attempts = [a for a in db.scalars(select(QuizAttempt).where(QuizAttempt.quiz_id == quiz.id)) if a.user_id in user_ids]
        quiz_rows.append({"week": quiz.week, "attempts": len(attempts),
                          "avg_score": round(statistics.mean(a.score for a in attempts), 2) if attempts else None,
                          "participation": round(len(attempts) / onboarded, 3) if onboarded else 0})

    sources = list(db.scalars(select(Source)))
    return {
        "days": [d.isoformat() for d in dates],
        "series": {"stories": stories, "duplicates_merged": dups, "items_fetched": fetched, "dau": dau,
                   "questions": q_series, "answers": a_series, "searches": searches},
        "totals": {
            "stories": sum(stories),
            "duplicates_merged": sum(dups),
            "avg_summary_seconds": round(statistics.mean(summary_secs), 2) if summary_secs else None,
            "users": len(users),
            "colleges": len({u.college_id for u in users}),
            "onboarded_users": onboarded,
            "dau_today": dau[-1],
            "digest_open_rate_today": round(dau[-1] / onboarded, 3) if onboarded else 0,
            "avg_dau": round(sum(dau) / days, 1),
            "streak_3_plus": sum(1 for s in streaks if s >= 3),
            "streak_7_plus": sum(1 for s in streaks if s >= 7),
            "questions": len(window_qs),
            "answer_rate": round(answered / len(window_qs), 3) if window_qs else None,
            "median_hours_to_first_answer": round(statistics.median(first_answer_hours), 1) if first_answer_hours else None,
            "avg_hours_to_first_answer": round(statistics.mean(first_answer_hours), 1) if first_answer_hours else None,
            "knowledge_base_answers": kb_size,
            "searches": sum(searches),
            "search_found_rate": round(found / sum(searches), 3) if sum(searches) else None,
            "sources_enabled": sum(1 for s in sources if s.enabled),
            "sources_failing": sum(1 for s in sources if s.enabled and s.last_error),
        },
        "answers_by_type": {k: by_type.get(k, 0) for k in ("peers", "seniors", "juniors", "alumni", "other")},
        "quiz": quiz_rows,
        "recent_runs": [{"started_at": r.started_at, "status": r.status, "items_fetched": r.items_fetched,
                         "items_new": r.items_new, "duplicates_merged": r.duplicates_merged,
                         "stories_summarized": r.stories_summarized, "summary_seconds": r.summary_seconds}
                        for r in runs[-8:][::-1]],
    }
