"""Inkling Telegram bot (Phase 1).

Commands:
  /start        - subscribe this chat to the daily digest
  /today        - get today's top stories right now
  /link 123456  - connect this chat to your Inkling account (code from your profile page)
  /stop         - unsubscribe

Linked users also get community questions they can answer. Replying to one of those
messages posts the reply as their answer (Ask Community, Phase 4).

Every minute the bot asks the backend which chats are due: linked accounts get a
personalised digest at their own digest time (and it counts towards their streak);
anonymous subscribers get the general digest at DIGEST_TIME (IST).
The bot never touches the database: it talks to the backend API only.
"""
import html
import logging
import os
import re
from datetime import datetime
from zoneinfo import ZoneInfo

import httpx
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, LinkPreviewOptions, Update
from telegram.constants import ParseMode
from telegram.error import Forbidden, TelegramError
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"), format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)
log = logging.getLogger("campuspulse.bot")

TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
API_URL = os.getenv("API_URL", "http://localhost:8000").rstrip("/")
WEB_URL = os.getenv("WEB_URL", "http://localhost:3000").rstrip("/")
BOT_API_TOKEN = os.getenv("BOT_API_TOKEN", "change-me-bot")
DIGEST_TIME = os.getenv("DIGEST_TIME", "08:00")  # HH:MM, Asia/Kolkata
HEADERS = {"X-Bot-Token": BOT_API_TOKEN}
IST = ZoneInfo("Asia/Kolkata")

CATEGORY_EMOJI = {
    "AI/ML": "🧠", "Web Dev": "🌐", "DSA & Interviews": "🧩", "Careers & Hiring": "💼",
    "Open Source": "🔓", "Cloud/DevOps": "☁️", "Security": "🛡️", "Startups": "🚀",
}


async def api(method: str, path: str, **kw) -> httpx.Response:
    async with httpx.AsyncClient(timeout=20) as client:
        resp = await client.request(method, f"{API_URL}{path}", headers=HEADERS, **kw)
        resp.raise_for_status()
        return resp


def format_digest(digest: dict) -> list[str]:
    """One header message plus one message per story (short messages read better on phones)."""
    stories = digest.get("stories", [])
    if not stories:
        return ["No stories yet today. The news engine runs every 6 hours; try /today again later."]
    msgs = [f"<b>✒️ Inkling · Today's top {len(stories)}</b>\nWhat changed in tech, in 3 minutes."]
    for i, s in enumerate(stories, 1):
        emoji = CATEGORY_EMOJI.get(s.get("category") or "", "📰")
        msgs.append(
            f"<b>{i}. {html.escape(s['title'])}</b>\n"
            f"{emoji} {html.escape(s.get('category') or 'Tech')}\n\n"
            f"{html.escape(s.get('summary') or '')}\n\n"
            f"<i>Why it matters:</i> {html.escape(s.get('why_it_matters') or '')}\n"
            f"🔗 <a href=\"{html.escape(s['url'])}\">Read at {html.escape(s.get('primary_source') or 'source')}</a>"
        )
    return msgs


async def send_digest(context: ContextTypes.DEFAULT_TYPE, chat_id: int | str) -> None:
    digest = (await api("GET", f"/bot/digest/{chat_id}")).json()
    messages = format_digest(digest)
    if digest.get("streak"):
        messages[0] += f"\n🔥 {digest['streak']}-day streak"
    for text in messages:
        await context.bot.send_message(chat_id, text, parse_mode=ParseMode.HTML,
                                       link_preview_options=LinkPreviewOptions(is_disabled=True))
    await context.bot.send_message(
        chat_id, "That's today's pulse.",
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Open the full digest", url=WEB_URL)]])
        if WEB_URL.startswith("https://") else None,
    )


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat = update.effective_chat
    await api("POST", "/bot/subscribers", json={"chat_id": str(chat.id), "username": chat.username})
    await update.message.reply_text(
        f"You're subscribed. Every day at {DIGEST_TIME} IST I'll send the 7 tech stories that matter most "
        "for students, each with a short summary and the original link.\n\n"
        "/today  get today's stories now\n"
        "/link 123456  connect your Inkling account for a personalised digest and streaks\n"
        "/stop  unsubscribe"
    )


async def today(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    try:
        await send_digest(context, update.effective_chat.id)
    except httpx.HTTPError:
        log.exception("Backend unreachable")
        await update.message.reply_text("The news server isn't responding right now. Try again in a minute.")


async def stop(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await api("DELETE", f"/bot/subscribers/{update.effective_chat.id}")
    await update.message.reply_text("Unsubscribed. Send /start any time to get the daily digest again.")


async def link(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not context.args:
        await update.message.reply_text("Send /link followed by the 6-digit code from your Inkling profile page.")
        return
    try:
        resp = await api("POST", "/bot/link", json={"chat_id": str(update.effective_chat.id), "code": context.args[0]})
    except httpx.HTTPStatusError as exc:
        detail = exc.response.json().get("detail", "That code didn't work.")
        await update.message.reply_text(detail)
        return
    body = resp.json()
    await update.message.reply_text(
        f"Linked to {body['name']}'s account. Your personalised digest arrives daily at {body['digest_time']} IST, "
        "and reading it here counts towards your streak."
    )


QUESTION_TAG = re.compile(r"#Q(\d+)")


async def send_community(context: ContextTypes.DEFAULT_TYPE) -> None:
    """Deliver new matching questions (and answers to your questions) to linked users."""
    try:
        items = (await api("GET", "/bot/notifications")).json()
    except httpx.HTTPError:
        log.exception("Could not load community notifications")
        return
    for n in items:
        q_link = f"{WEB_URL}/questions/{n['question_id']}"
        if n["kind"] == "question":
            text = (f"<b>❓ A question for {html.escape(n['target'].lower() if n['target'] != 'Anyone' else 'you')}</b>\n"
                    f"From {html.escape(n['asker'])}\n\n<b>{html.escape(n['title'])}</b>\n"
                    f"{html.escape(n['body'] or '')}\n\n"
                    f"<i>Reply to this message to answer.</i> #Q{n['question_id']}")
        else:
            text = (f"<b>💬 New answer to your question</b>\n<b>{html.escape(n['title'])}</b>\n\n"
                    f"{html.escape(n['answer'] or '')}\n— {html.escape(n['answerer'] or '')}\n\n"
                    f"<a href=\"{html.escape(q_link)}\">Open on Inkling</a> #Q{n['question_id']}")
        try:
            await context.bot.send_message(n["chat_id"], text, parse_mode=ParseMode.HTML,
                                           link_preview_options=LinkPreviewOptions(is_disabled=True))
            await api("POST", f"/bot/notifications/{n['id']}/sent")
        except Forbidden:
            await api("POST", f"/bot/notifications/{n['id']}/sent")  # user blocked the bot
        except (TelegramError, httpx.HTTPError):
            log.exception("Failed to deliver notification %s", n["id"])


async def reply_answer(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """A reply to a question message becomes an answer on Inkling."""
    original = update.message.reply_to_message
    match = QUESTION_TAG.search((original.text or original.caption or "")) if original else None
    if not match:
        return
    try:
        await api("POST", "/bot/answers", json={"chat_id": str(update.effective_chat.id),
                                                 "question_id": int(match.group(1)), "body": update.message.text})
    except httpx.HTTPStatusError as exc:
        await update.message.reply_text(exc.response.json().get("detail", "That didn't post. Try again on the website."))
        return
    await update.message.reply_text("Posted your answer. Thanks for helping!")


async def tick(context: ContextTypes.DEFAULT_TYPE) -> None:
    """Runs every minute: community notifications, then digests whose time is now."""
    await send_community(context)
    hhmm = datetime.now(IST).strftime("%H:%M")
    try:
        chat_ids = (await api("GET", "/bot/due", params={"hhmm": hhmm, "default": DIGEST_TIME})).json()
    except httpx.HTTPError:
        log.exception("Could not load due chats for %s", hhmm)
        return
    if chat_ids:
        await broadcast(context, chat_ids)


async def broadcast(context: ContextTypes.DEFAULT_TYPE, chat_ids: list[str]) -> None:
    sent = 0
    for chat_id in chat_ids:
        try:
            await send_digest(context, chat_id)
            sent += 1
        except Forbidden:  # user blocked the bot
            await api("DELETE", f"/bot/subscribers/{chat_id}")
        except (TelegramError, httpx.HTTPError):
            log.exception("Failed to send digest to %s", chat_id)
    log.info("Daily digest sent to %d/%d subscribers", sent, len(chat_ids))


def main() -> None:
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("today", today))
    app.add_handler(CommandHandler("stop", stop))
    app.add_handler(CommandHandler("link", link))
    app.add_handler(MessageHandler(filters.REPLY & filters.TEXT & ~filters.COMMAND, reply_answer))
    # Fire at the start of every minute so HH:MM matches exactly once per day per chat.
    first = 60 - datetime.now(IST).second
    app.job_queue.run_repeating(tick, interval=60, first=first)
    log.info("Bot running; default digest at %s IST, linked users at their own time", DIGEST_TIME)
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
