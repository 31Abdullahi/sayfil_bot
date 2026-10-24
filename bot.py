
import asyncio
import logging
import os
from datetime import datetime, timedelta, timezone

import requests
from telegram import ChatPermissions, Update
from telegram.constants import ChatMemberStatus
from telegram.error import TelegramError
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

TOKEN = "8944546455:AAF2nHvj66znk2XfBjjao0vY07XfJpD0iRc"
NEWS_URL = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"

LAST_SENT = set()
AUTO_NEWS_CHATS = set()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)
logging.getLogger("httpx").setLevel(logging.WARNING)
logger = logging.getLogger(__name__)


# ---------------- WELCOME SYSTEM ----------------

async def welcome_new(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message
    chat = update.effective_chat

    if not message or not chat:
        return

    for member in message.new_chat_members:
        if member.id == context.bot.id:
            continue

        name = member.full_name
        await message.reply_text(
            f"Welcome {name}! 🎉 to {chat.title}, "
            "read pinned 📌, use /news for high news"
        )


async def goodbye(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message

    if message and message.left_chat_member:
        name = message.left_chat_member.full_name
        await message.reply_text(f"Goodbye {name} 👋")


# ---------------- ADMIN CHECK ----------------

async def is_admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat = update.effective_chat
    user = update.effective_user

    if not chat or not user:
        return False

    try:
        member = await context.bot.get_chat_member(
            chat_id=chat.id,
            user_id=user.id,
        )
        return member.status in (
            ChatMemberStatus.ADMINISTRATOR,
            ChatMemberStatus.OWNER,
        )
    except TelegramError:
        return False


async def require_admin(update, context):
    message = update.effective_message

    if not await is_admin(update, context):
        if message:
            await message.reply_text(
                "Only group administrators can use this command."
            )
        return False

    return True


# ---------------- ANTI-LINK / ANTI-SPAM ----------------

async def check_link(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message
    chat = update.effective_chat
    user = update.effective_user

    if not message or not chat or not user or not message.text:
        return

    blocked = (
        "http://",
        "https://",
        "t.me/",
        "telegram.me",
        "www.",
    )

    if not any(word in message.text.lower() for word in blocked):
        return

    try:
        admins = await context.bot.get_chat_administrators(chat.id)
        admin_ids = {admin.user.id for admin in admins}

        if user.id in admin_ids:
            return

        await message.delete()

        warning = await context.bot.send_message(
            chat_id=chat.id,
            text="Links not allowed for non-admins ❌",
        )

        if context.job_queue:
            context.job_queue.run_once(
                delete_warning,
                when=5,
                data={
                    "chat_id": chat.id,
                    "message_id": warning.message_id,
                },
            )

    except TelegramError as error:
        logger.warning(
            "Anti-link moderation failed. "
            "Check whether the bot is an admin: %s",
            error,
        )


async def delete_warning(context: ContextTypes.DEFAULT_TYPE):
    job = context.job

    if not job or not job.data:
        return

    try:
        await context.bot.delete_message(
            chat_id=job.data["chat_id"],
            message_id=job.data["message_id"],
        )
    except TelegramError:
        pass


# ---------------- START ----------------

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message

    if message:
        await message.reply_text(
            "Welcome! I am your group moderation bot.\n\n"
            "Commands:\n"
            "/news - Upcoming high-impact news\n"
            "/autonews - Toggle automatic news alerts\n"
            "/ban - Reply to a user's message\n"
            "/unban USER_ID - Unban a user\n"
            "/mute [minutes] - Reply to a user's message\n"
            "/unmute - Reply to a user's message\n"
            "/pin - Reply to a message\n"
            "/unpin - Unpin a message"
        )


# ---------------- BAN / UNBAN ----------------

async def ban(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await require_admin(update, context):
        return

    message = update.effective_message
    chat = update.effective_chat

    if not message or not chat:
        return

    target = message.reply_to_message

    if not target or not target.from_user:
        await message.reply_text("Reply to a user's message with /ban.")
        return

    try:
        await context.bot.ban_chat_member(
            chat.id, target.from_user.id
        )
        await message.reply_text(
            f"Banned {target.from_user.full_name}."
        )
    except TelegramError as error:
        await message.reply_text(f"Ban failed: {error}")


async def unban(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await require_admin(update, context):
        return

    message = update.effective_message
    chat = update.effective_chat

    if not message or not chat:
        return

    user_id = None

    if message.reply_to_message and message.reply_to_message.from_user:
        user_id = message.reply_to_message.from_user.id
    elif context.args:
        try:
            user_id = int(context.args[0])
        except ValueError:
            pass

    if user_id is None:
        await message.reply_text(
            "Use /unban USER_ID or reply to a user's message."
        )
        return

    try:
        await context.bot.unban_chat_member(
            chat.id,
            user_id,
            only_if_banned=True,
        )
        await message.reply_text(f"Unbanned user ID {user_id}.")
    except TelegramError as error:
        await message.reply_text(f"Unban failed: {error}")


# ---------------- MUTE / UNMUTE ----------------

async def mute(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await require_admin(update, context):
        return

    message = update.effective_message
    chat = update.effective_chat

    if not message or not chat:
        return

    target = message.reply_to_message

    if not target or not target.from_user:
        await message.reply_text("Reply to a user's message with /mute [minutes].")
        return

    minutes = 60

    if context.args:
        try:
            minutes = int(context.args[0])
            if not 1 <= minutes <= 10080:
                raise ValueError
        except ValueError:
            await message.reply_text(
                "Enter a duration from 1 to 10080 minutes."
            )
            return

    permissions = ChatPermissions(
        can_send_messages=False,
        can_send_audios=False,
        can_send_documents=False,
        can_send_photos=False,
        can_send_videos=False,
        can_send_video_notes=False,
        can_send_voice_notes=False,
        can_send_polls=False,
        can_send_other_messages=False,
        can_add_web_page_previews=False,
    )

    try:
        await context.bot.restrict_chat_member(
            chat.id,
            target.from_user.id,
            permissions=permissions,
            until_date=datetime.now(timezone.utc)
            + timedelta(minutes=minutes),
        )
        await message.reply_text(
            f"Muted {target.from_user.full_name} for {minutes} minutes."
        )
    except TelegramError as error:
        await message.reply_text(f"Mute failed: {error}")


async def unmute(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await require_admin(update, context):
        return

    message = update.effective_message
    chat = update.effective_chat

    if not message or not chat:
        return

    target = message.reply_to_message

    if not target or not target.from_user:
        await message.reply_text("Reply to a user's message with /unmute.")
        return

    permissions = ChatPermissions(
        can_send_messages=True,
        can_send_audios=True,
        can_send_documents=True,
        can_send_photos=True,
        can_send_videos=True,
        can_send_video_notes=True,
        can_send_voice_notes=True,
        can_send_polls=True,
        can_send_other_messages=True,
        can_add_web_page_previews=True,
    )

    try:
        await context.bot.restrict_chat_member(
            chat.id,
            target.from_user.id,
            permissions=permissions,
        )
        await message.reply_text(
            f"Unmuted {target.from_user.full_name}."
        )
    except TelegramError as error:
        await message.reply_text(f"Unmute failed: {error}")


# ---------------- PIN / UNPIN ----------------

async def pin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await require_admin(update, context):
        return

    message = update.effective_message

    if not message or not update.effective_chat:
        return

    target = message.reply_to_message

    if not target:
        await message.reply_text("Reply to a message with /pin.")
        return

    try:
        await target.pin()
        await message.reply_text("Message pinned 📌")
    except TelegramError as error:
        await message.reply_text(f"Pin failed: {error}")


async def unpin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await require_admin(update, context):
        return

    message = update.effective_message
    chat = update.effective_chat

    if not message or not chat:
        return

    try:
        if message.reply_to_message:
            await context.bot.unpin_chat_message(
                chat.id,
                message.reply_to_message.message_id,
            )
        else:
            await context.bot.unpin_chat_message(chat.id)

        await message.reply_text("Message unpinned.")
    except TelegramError as error:
        await message.reply_text(f"Unpin failed: {error}")


# ---------------- HIGH-IMPACT NEWS ----------------

def fetch_calendar_sync():
    response = requests.get(NEWS_URL, timeout=20)
    response.raise_for_status()

    data = response.json()

    if not isinstance(data, list):
        raise ValueError("Unexpected news calendar format")

    return data


async def fetch_calendar():
    return await asyncio.to_thread(fetch_calendar_sync)


def parse_event_date(event):
    try:
        value = str(event["date"]).replace("Z", "+00:00")
        date = datetime.fromisoformat(value)

        if date.tzinfo is None:
            date = date.replace(tzinfo=timezone.utc)

        return date.astimezone(timezone.utc)
    except (KeyError, TypeError, ValueError):
        return None


def get_high_news(events):
    result = []

    for event in events:
        if str(event.get("impact", "")).lower() != "high":
            continue

        event_date = parse_event_date(event)

        if event_date:
            result.append((event_date, event))

    return sorted(result, key=lambda item: item[0])


async def news(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message

    if not message:
        return

    await message.reply_text("Fetching high-impact news...")

    try:
        events = get_high_news(await fetch_calendar())
    except Exception as error:
        logger.warning("News fetch failed: %s", error)
        await message.reply_text(
            "Unable to fetch news right now. Please try again later."
        )
        return

    now = datetime.now(timezone.utc)
    upcoming = [
        (date, event)
        for date, event in events
        if date >= now
    ][:7]

    if not upcoming:
        await message.reply_text("No upcoming high-impact news found.")
        return

    lines = ["📅 NEXT 7 HIGH-IMPACT NEWS EVENTS"]

    for date, event in upcoming:
        country = event.get("country", "Unknown")
        title = event.get("title", "Untitled")
        lines.append(
            f"\n🌍 {country} - {title}\n"
            f"🕒 {date.strftime('%d %b %Y, %H:%M UTC')}"
        )

    await message.reply_text("\n".join(lines))


async def autonews(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message
    chat = update.effective_chat

    if not message or not chat:
        return

    if chat.type != "private":
        if not await require_admin(update, context):
            return

    if chat.id in AUTO_NEWS_CHATS:
        AUTO_NEWS_CHATS.remove(chat.id)
        await message.reply_text("Automatic news alerts: OFF ❌")
    else:
        AUTO_NEWS_CHATS.add(chat.id)
        await message.reply_text("Automatic news alerts: ON ✅")


async def check_news(context: ContextTypes.DEFAULT_TYPE):
    try:
        events = get_high_news(await fetch_calendar())
    except Exception as error:
        logger.warning("Automatic news check failed: %s", error)
        return

    now = datetime.now(timezone.utc)
    cutoff = now + timedelta(minutes=90)

    for date, event in events:
        if not now <= date <= cutoff:
            continue

        key = (
            str(event.get("date", "")),
            str(event.get("country", "")),
            str(event.get("title", "")),
        )

        minutes = max(0, int((date - now).total_seconds() / 60))
        country = event.get("country", "Unknown")
        title = event.get("title", "Untitled")

        for chat_id in list(AUTO_NEWS_CHATS):
            sent_key = (chat_id, key)

            if sent_key in LAST_SENT:
                continue

            try:
                await context.bot.send_message(
                    chat_id=chat_id,
                    text=(
                        f"🚨 HIGH IMPACT IN {minutes} MIN! "
                        f"{country} {title}"
                    ),
                )
                LAST_SENT.add(sent_key)
            except TelegramError as error:
                logger.warning(
                    "Could not send alert to %s: %s",
                    chat_id,
                    error,
                )


# ---------------- MAIN ----------------

def main():
    token = os.getenv("BOT_TOKEN", TOKEN)

    app = ApplicationBuilder().token(token).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("ban", ban))
    app.add_handler(CommandHandler("unban", unban))
    app.add_handler(CommandHandler("mute", mute))
    app.add_handler(CommandHandler("unmute", unmute))
    app.add_handler(CommandHandler("pin", pin))
    app.add_handler(CommandHandler("unpin", unpin))
    app.add_handler(CommandHandler("news", news))
    app.add_handler(CommandHandler("autonews", autonews))

    app.add_handler(
        MessageHandler(
            filters.StatusUpdate.NEW_CHAT_MEMBERS,
            welcome_new,
        )
    )
    app.add_handler(
        MessageHandler(
            filters.StatusUpdate.LEFT_CHAT_MEMBER,
            goodbye,
        )
    )

    # Group 1 ensures the link checker also sees text handled in group 0.
    app.add_handler(
        MessageHandler(filters.TEXT, check_link),
        group=1,
    )

    app.job_queue.run_repeating(
        check_news,
        interval=600,
        first=10,
        name="high-impact-news",
    )

    print("Bot starting...")
    app.run_polling()


if __name__ == "__main__":
    main()
