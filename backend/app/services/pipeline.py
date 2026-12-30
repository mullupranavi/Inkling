"""The news pipeline: fetch → store → embed → dedup → rank → summarize.

Run by the scheduler every FETCH_INTERVAL_HOURS, or manually:
    python -m app.jobs.run_pipeline
"""
import logging
import time
from collections.abc import Callable
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.models import JobRun, RawItem, Source, Story, StoryItem
from app.services.dedup import Candidate, embedding_text, find_matching_story
from app.services.embeddings import embed_texts, threshold_for
from app.services.fetchers import FetchedItem, get_fetcher
from app.services.companies import link_stories
from app.services.learn import ensure_learn_cards
from app.services.ranking import ItemSignal, engagement_references, rank_story
from app.services.summarizer import score_relevance, summarize_story
from app.services.url_normalize import normalize_url

log = logging.getLogger(__name__)
RERANK_DAYS = 7

FetchFn = Callable[[Source], list[FetchedItem]]


def aware(dt: datetime) -> datetime:
    """SQLite returns naive datetimes; treat them as UTC."""
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def default_fetch(source: Source) -> list[FetchedItem]:
    return get_fetcher(source.type, source.url).fetch()


# --- Steps ---------------------------------------------------------------------------

def fetch_all(db: Session, run: JobRun, fetch: FetchFn) -> list[tuple[Source, FetchedItem]]:
    """Fetch every enabled source. One broken source never stops the others."""
    results: list[tuple[Source, FetchedItem]] = []
    errors: list[str] = []
    for source in db.scalars(select(Source).where(Source.enabled.is_(True))):
        try:
            items = fetch(source)
            results += [(source, it) for it in items if it.title and it.url]
            source.last_fetched_at, source.last_error = datetime.now(timezone.utc), None
            log.info("Fetched %3d items from %s", len(items), source.name)
        except Exception as exc:  # noqa: BLE001 - log and continue with other sources
            source.last_error = str(exc)[:500]
            errors.append(f"{source.name}: {exc}")
            log.exception("Fetching %s failed", source.name)
    run.items_fetched = len(results)
    if errors:
        run.errors = "\n".join(errors)[:4000]
    return results


def ingest(db: Session, fetched: list[tuple[Source, FetchedItem]]) -> list[RawItem]:
    """Insert new (source, url) pairs; refresh vote/comment counts on ones we already have."""
    norms = {normalize_url(it.url) for _, it in fetched}
    existing = {(ri.source_id, ri.normalized_url): ri
                for ri in db.scalars(select(RawItem).where(RawItem.normalized_url.in_(norms)))}
    new_items: list[RawItem] = []
    for source, it in fetched:
        norm = normalize_url(it.url)
        if not norm:
            continue
        key = (source.id, norm)
        if key in existing:  # seen this exact post before: engagement may have grown
            ri = existing[key]
            ri.score, ri.comments = max(ri.score, it.score), max(ri.comments, it.comments)
            continue
        ri = RawItem(source=source, external_id=it.external_id, title=it.title[:500], url=it.url[:1000],
                     normalized_url=norm[:1000], discussion_url=it.discussion_url, excerpt=it.excerpt,
                     score=it.score, comments=it.comments, published_at=it.published_at)
        db.add(ri)
        existing[key] = ri
        new_items.append(ri)
    db.flush()
    return new_items


def group_into_stories(db: Session, new_items: list[RawItem]) -> int:
    """Attach each new item to an existing story, or start a new one.

    Layer 1 (exact): same normalised URL as an item already in a story.
    Layer 2 (fuzzy): embedding cosine similarity above the threshold with a recent item.
    Returns how many items were merged into an existing story.
    """
    s = get_settings()
    if not new_items:
        return 0
    model, vectors = embed_texts([embedding_text(ri.title, ri.excerpt) for ri in new_items])
    for ri, vec in zip(new_items, vectors):
        ri.embedding, ri.embedding_model = vec, model
    threshold = threshold_for(model)

    # Layer 1 lookup: URL -> story for items already grouped.
    url_story: dict[str, int] = dict(db.execute(
        select(RawItem.normalized_url, StoryItem.story_id)
        .join(StoryItem, StoryItem.raw_item_id == RawItem.id)
        .where(RawItem.normalized_url.in_({ri.normalized_url for ri in new_items}))
    ).all())

    # Layer 2 candidates: recent items embedded with the same model.
    since = datetime.now(timezone.utc) - timedelta(hours=s.dedup_window_hours)
    rows = db.execute(
        select(StoryItem.story_id, RawItem.embedding)
        .join(RawItem, RawItem.id == StoryItem.raw_item_id)
        .where(RawItem.published_at >= since, RawItem.embedding.is_not(None), RawItem.embedding_model == model)
    ).all()
    candidates = [Candidate(story_id=sid, embedding=list(emb)) for sid, emb in rows]

    merged = 0
    for ri in new_items:
        story_id = url_story.get(ri.normalized_url) or find_matching_story(ri.embedding, candidates, threshold)
        if story_id is None:
            story = Story(title=ri.title, url=ri.url)
            db.add(story)
            db.flush()
            story_id = story.id
        else:
            merged += 1
        db.add(StoryItem(story_id=story_id, raw_item_id=ri.id))
        url_story[ri.normalized_url] = story_id
        candidates.append(Candidate(story_id=story_id, embedding=ri.embedding))
    db.flush()
    return merged


def _signals(story: Story) -> list[ItemSignal]:
    return [ItemSignal(source_type=it.source.type, source_name=it.source.name, score=it.score,
                       comments=it.comments, credibility=it.source.credibility_score,
                       published_at=aware(it.published_at)) for it in story.items]


def rerank(db: Session) -> list[Story]:
    """Recompute rank for recent stories; LLM-score relevance only for the top candidates."""
    s = get_settings()
    since = datetime.now(timezone.utc) - timedelta(days=RERANK_DAYS)
    stories = list(db.scalars(
        select(Story).where(Story.created_at >= since)
        .options(selectinload(Story.items).selectinload(RawItem.source))
    ))
    if not stories:
        return []
    refs = engagement_references([sig for st in stories for sig in _signals(st)])

    def apply(st: Story) -> None:
        parts = rank_story(_signals(st), st.relevance_score, refs)
        st.engagement_score, st.recency_score = parts.engagement, parts.recency
        st.credibility_score, st.rank_score = parts.credibility, parts.total
        # The best-engaged item becomes the story's main link.
        if st.items:
            st.url = st.items[0].url

    for st in stories:
        apply(st)
    stories.sort(key=lambda st: st.rank_score, reverse=True)
    score_relevance(stories[: s.relevance_top_n])
    for st in stories:
        apply(st)
    stories.sort(key=lambda st: st.rank_score, reverse=True)
    return stories


def summarize_top(stories: list[Story]) -> tuple[int, float]:
    """Summarize the top-N ranked stories that don't have a cached summary yet."""
    s = get_settings()
    todo = [st for st in stories[: s.summarize_top_n] if not st.summarized_at]
    started = time.perf_counter()
    for st in todo:
        summarize_story(st)
    return len(todo), round(time.perf_counter() - started, 2)


def prepare_learn_cards(db: Session, ranked: list[Story]) -> None:
    """Pre-generate learn cards for the top stories so they open instantly. Never fails the run."""
    for st in [st for st in ranked if st.summarized_at][: get_settings().learn_cards_for_top_n]:
        try:
            ensure_learn_cards(db, st)
        except Exception:  # noqa: BLE001
            db.rollback()
            log.exception("Learn card generation failed for story %s", st.id)


# --- Orchestration -------------------------------------------------------------------

def run_pipeline(db: Session, fetch: FetchFn = default_fetch) -> JobRun:
    run = JobRun(job="news_pipeline")
    db.add(run)
    db.commit()
    try:
        fetched = fetch_all(db, run, fetch)
        new_items = ingest(db, fetched)
        run.items_new = len(new_items)
        run.duplicates_merged = group_into_stories(db, new_items)
        ranked = rerank(db)
        link_stories(db, ranked)  # company radar: tag stories that mention a tracked company
        run.stories_summarized, run.summary_seconds = summarize_top(ranked)
        db.commit()
        prepare_learn_cards(db, ranked)
        run.status = "partial" if run.errors else "ok"
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        log.exception("Pipeline failed")
        run = db.merge(run)
        run.status, run.errors = "failed", f"{run.errors or ''}\n{exc}".strip()[:4000]
    run.finished_at = datetime.now(timezone.utc)
    db.commit()
    log.info("Pipeline %s: fetched=%d new=%d merged=%d summarized=%d (%.1fs)", run.status, run.items_fetched,
             run.items_new, run.duplicates_merged, run.stories_summarized, run.summary_seconds)
    return run
