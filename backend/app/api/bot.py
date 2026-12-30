"""Endpoints used only by the Telegram bot (shared-secret header auth)."""
from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db
from app.api.stories import build_digest
from datetime import datetime, timedelta, timezone

from app.api.community import create_answer
from app.models import Answer, Notification, Question, Story, TelegramSubscriber, User
from app.services.translate import TranslationUnavailable, translate_story
from app.services.community import author_label, describe_target
from app.services.otp import find_code_any_email
from app.services.profile import record_open, streak_days

router = APIRouter(prefix="/bot", tags=["bot"])


def require_bot(x_bot_token: str = Header(...)) -> None:
    if x_bot_token != get_settings().bot_api_token:
        raise HTTPException(401, "Invalid bot token")


class SubscribeIn(BaseModel):
    chat_id: str
    username: str | None = None


@router.post("/subscribers", dependencies=[Depends(require_bot)])
def subscribe(body: SubscribeIn, db: Session = Depends(get_db)):
    sub = db.scalar(select(TelegramSubscriber).where(TelegramSubscriber.chat_id == body.chat_id))
    if sub:
        sub.active, sub.username = True, body.username
    else:
        db.add(TelegramSubscriber(chat_id=body.chat_id, username=body.username))
    db.commit()
    return {"subscribed": True}


@router.delete("/subscribers/{chat_id}", dependencies=[Depends(require_bot)])
def unsubscribe(chat_id: str, db: Session = Depends(get_db)):
    sub = db.scalar(select(TelegramSubscriber).where(TelegramSubscriber.chat_id == chat_id))
    if sub:
        sub.active = False
        db.commit()
    return {"subscribed": False}


@router.get("/subscribers", dependencies=[Depends(require_bot)])
def list_subscribers(db: Session = Depends(get_db)) -> list[str]:
    return list(db.scalars(select(TelegramSubscriber.chat_id).where(TelegramSubscriber.active.is_(True))))


# --- Phase 2: account linking and per-user delivery time ---

class LinkIn(BaseModel):
    chat_id: str
    code: str


@router.post("/link", dependencies=[Depends(require_bot)])
def link_account(body: LinkIn, db: Session = Depends(get_db)):
    """`/link 123456` in Telegram: attach this chat to the Inkling account that made the code."""
    row = find_code_any_email(db, "telegram", body.code)
    if not row or not row.user_id:
        raise HTTPException(400, "That code is wrong or expired. Get a new one from your profile page.")
    # A chat can belong to only one account.
    for other in db.scalars(select(User).where(User.telegram_chat_id == body.chat_id)):
        other.telegram_chat_id = None
    db.flush()
    user = db.get(User, row.user_id)
    user.telegram_chat_id = body.chat_id
    db.commit()
    return {"linked": True, "name": user.name, "digest_time": user.digest_time}


@router.get("/due", dependencies=[Depends(require_bot)])
def due_chats(hhmm: str, default: str = "08:00", db: Session = Depends(get_db)) -> list[str]:
    """Chats whose digest is due at local time `hhmm`.

    Linked accounts use their own digest_time; anonymous /start subscribers use `default`.
    """
    linked = list(db.scalars(select(User.telegram_chat_id).where(User.telegram_chat_id.is_not(None))))
    due = list(db.scalars(select(User.telegram_chat_id).where(User.telegram_chat_id.is_not(None),
                                                              User.digest_time == hhmm)))
    if hhmm == default:
        due += [c for c in db.scalars(select(TelegramSubscriber.chat_id).where(TelegramSubscriber.active.is_(True)))
                if c not in linked]
    return due


@router.get("/digest/{chat_id}", dependencies=[Depends(require_bot)])
def chat_digest(chat_id: str, db: Session = Depends(get_db)):
    """Digest for one chat: personalised (and counted for the streak) if the chat is linked."""
    user = db.scalar(select(User).where(User.telegram_chat_id == chat_id))
    digest = build_digest(db, user)
    if user:
        record_open(db, user.id, "telegram")
        digest.streak = streak_days(db, user.id)[0]
        if user.language in ("te", "hi"):  # best effort: keep English if translation isn't available
            for out in digest.stories:
                story = db.get(Story, out.id)
                try:
                    t = translate_story(db, story, user.language)
                    out.summary, out.why_it_matters = t.summary, t.why_it_matters
                except TranslationUnavailable:
                    break
    return digest


# --- Phase 4: community questions on Telegram ---

@router.get("/notifications", dependencies=[Depends(require_bot)])
def pending_notifications(db: Session = Depends(get_db)):
    """New questions for linked users who can answer them, and new answers to their questions."""
    since = datetime.now(timezone.utc) - timedelta(days=2)
    rows = db.execute(
        select(Notification, User.telegram_chat_id).join(User, User.id == Notification.user_id)
        .where(Notification.telegram_sent.is_(False), Notification.created_at >= since,
               User.telegram_chat_id.is_not(None)).order_by(Notification.id).limit(50)
    ).all()
    out = []
    for n, chat_id in rows:
        q = db.get(Question, n.question_id)
        if not q or q.hidden:
            n.telegram_sent = True
            continue
        a = db.get(Answer, n.answer_id) if n.answer_id else None
        out.append({"id": n.id, "chat_id": chat_id, "kind": n.kind, "question_id": q.id, "title": q.title,
                    "body": q.body[:600], "target": describe_target(db, q),
                    "asker": author_label(db, q.author),
                    "answer": a.body[:900] if a else None, "answerer": author_label(db, a.author) if a else None})
    db.commit()
    return out


@router.post("/notifications/{nid}/sent", dependencies=[Depends(require_bot)])
def mark_sent(nid: int, db: Session = Depends(get_db)):
    n = db.get(Notification, nid)
    if n:
        n.telegram_sent = True
        db.commit()
    return {"ok": True}


class TelegramAnswerIn(BaseModel):
    chat_id: str
    question_id: int
    body: str


@router.post("/answers", dependencies=[Depends(require_bot)])
def answer_from_telegram(body: TelegramAnswerIn, db: Session = Depends(get_db)):
    """A user replied to a question message in Telegram: post it as their answer."""
    user = db.scalar(select(User).where(User.telegram_chat_id == body.chat_id))
    if not user:
        raise HTTPException(403, "Link your Inkling account first: get a code on your profile page, then /link.")
    if len(body.body.strip()) < 20:
        raise HTTPException(422, "Answers need at least 20 characters. Reply again with a bit more detail.")
    q = db.get(Question, body.question_id)
    if not q or q.hidden:
        raise HTTPException(404, "That question isn't available any more.")
    a = create_answer(db, user, q, body.body[:6000], via="telegram")
    return {"answer_id": a.id, "question_id": q.id}
