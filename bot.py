"""
EMMAKELLY ACADEMY Telegram Bot
python-telegram-bot v20+ | Deploy on Render
Env: BOT_TOKEN, ADMIN_ID, GROUP_ID, PORT
"""

import asyncio
import html
import json
import logging
import os
import re
import sys
import threading
import time
from datetime import datetime, timedelta, timezone, time as dtime
from functools import wraps
from http.server import BaseHTTPRequestHandler, HTTPServer

import requests
from telegram import ChatPermissions, Update
from telegram.constants import ChatMemberStatus, ChatType, ParseMode
from telegram.ext import (
    Application,
    ChatMemberHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

# ------------------------------------------------------------------ CONFIG
BOT_TOKEN = os.environ.get("BOT_TOKEN", "")
ADMIN_ID = int(os.environ.get("ADMIN_ID", "0") or 0)
GROUP_ID = os.environ.get("GROUP_ID", "").strip()
PORT = int(os.environ.get("PORT", "10000") or 10000)

BRAND = "EMMAKELLY ACADEMY"
GROUPS_FILE = "groups.json"
SETUPS_FILE = "setups.json"
WARNS_FILE = "warns.json"

logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(message)s",
    level=logging.INFO,
    stream=sys.stdout,
)
log = logging.getLogger("emmakelly-bot")

UTC = timezone.utc
try:
    from zoneinfo import ZoneInfo

    WAT = ZoneInfo("Africa/Lagos")
    ET = ZoneInfo("America/New_York")
except Exception:  # tzdata missing -> fixed offsets
    WAT = timezone(timedelta(hours=1))
    ET = timezone(timedelta(hours=-5))

GROUP_TYPES = (ChatType.GROUP, ChatType.SUPERGROUP)

# ------------------------------------------------------------------ JSON STORAGE
_file_lock = threading.Lock()


def load_json(path, default):
    with _file_lock:
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return default


def save_json(path, data):
    with _file_lock:
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            log.error("Could not save %s: %s", path, e)


def get_groups():
    return [int(g) for g in load_json(GROUPS_FILE, [])]


def add_group_id(chat_id):
    groups = get_groups()
    if int(chat_id) not in groups:
        groups.append(int(chat_id))
        save_json(GROUPS_FILE, groups)
        log.info("Registered new group: %s | total groups: %s", chat_id, len(groups))


def add_group(chat):
    """Register a group chat in groups.json (ignores private chats)."""
    try:
        if chat and chat.type in GROUP_TYPES:
            add_group_id(chat.id)
    except Exception as e:
        log.error("add_group error: %s", e)


def remove_group(chat_id):
    groups = [g for g in get_groups() if g != int(chat_id)]
    save_json(GROUPS_FILE, groups)
    log.info("Removed group: %s | total groups: %s", chat_id, len(groups))


# ------------------------------------------------------------------ KEEP ALIVE
class KeepAliveHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.end_headers()
        self.wfile.write(b"EMMAKELLY ACADEMY bot is running")

    def do_HEAD(self):
        self.send_response(200)
        self.end_headers()

    def log_message(self, *args):
        pass


def run_keepalive():
    server = HTTPServer(("0.0.0.0", PORT), KeepAliveHandler)
    log.info("Keep-alive server listening on 0.0.0.0:%s", PORT)
    server.serve_forever()


# ------------------------------------------------------------------ HELPERS
def esc(s):
    return html.escape(str(s if s is not None else ""))


def user_mention(user):
    if user.username:
        return "@" + esc(user.username)
    return f'<a href="tg://user?id={user.id}">{esc(user.full_name)}</a>'


async def is_admin(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    user = update.effective_user
    chat = update.effective_chat
    msg = update.effective_message
    if user and user.id == ADMIN_ID:
        return True
    if msg and msg.sender_chat and chat and msg.sender_chat.id == chat.id:
        return True  # anonymous group admin
    if not user or not chat or chat.type not in GROUP_TYPES:
        return False
    try:
        m = await context.bot.get_chat_member(chat.id, user.id)
        return m.status in (ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.OWNER)
    except Exception as e:
        log.warning("get_chat_member failed: %s", e)
        return False


async def is_admin_id(context, chat_id, user_id) -> bool:
    if user_id == ADMIN_ID:
        return True
    try:
        m = await context.bot.get_chat_member(chat_id, user_id)
        return m.status in (ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.OWNER)
    except Exception:
        return False


def admin_only(func):
    @wraps(func)
    async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE):
        add_group(update.effective_chat)
        if not await is_admin(update, context):
            await update.effective_message.reply_text("❌ Admins only")
            return
        return await func(update, context)

    return wrapper


async def broadcast(bot, text, parse_mode=ParseMode.HTML):
    groups = get_groups()
    sent = 0
    for gid in groups:
        try:
            await bot.send_message(gid, text, parse_mode=parse_mode, disable_web_page_preview=True)
            sent += 1
        except Exception as e:
            log.error("Broadcast to %s failed: %s", gid, e)
        await asyncio.sleep(0.05)
    log.info("Broadcast sent to %s/%s groups", sent, len(groups))
    return sent, len(groups)


async def get_target(update: Update):
    msg = update.effective_message
    if msg.reply_to_message and msg.reply_to_message.from_user:
        return msg.reply_to_message.from_user
    await msg.reply_text("↩️ Reply to the user's message with this command.")
    return None


async def group_only(update: Update) -> bool:
    if update.effective_chat.type not in GROUP_TYPES:
        await update.effective_message.reply_text("Use this command inside a group.")
        return False
    return True


# ------------------------------------------------------------------ TEXTS
RULES_TEXT = (
    "📜 <b>Group Rules</b>\n\n"
    "1. Be respectful\n"
    "2. No spam / No links for members\n"
    "3. No porn\n"
    "4. No scams\n"
    "5. Manage risk"
)

MEMBER_COMMANDS = (
    "👤 <b>Member Commands</b>\n"
    "/help - Show bot help\n"
    "/commands - Show commands\n"
    "/rules - Group rules\n"
    "/setups - Last 5 setups\n"
    "/birthday @name - Birthday message (or reply to someone)"
)

ADMIN_COMMANDS = (
    "🛡️ <b>Admin Commands</b>\n"
    "/announce [msg] - Announce to all groups (or reply)\n"
    "/pin - Pin replied message\n"
    "/warn - Warn replied user\n"
    "/mute - Mute replied user\n"
    "/unmute - Unmute replied user\n"
    "/ban - Ban replied user\n"
    "/unban [user_id] - Unban by ID\n"
    "/testwelcome - Test welcome\n"
    "/testnews - Test news alerts\n"
    "/testgreetings - Test greetings\n"
    "/checkapi - News API status\n"
    "/debug_news - News debug info\n"
    "/force_news - Force send today's High news"
)


def welcome_text(mention):
    return (
        f"Welcome {mention} to our Trading Community! 🎉\n\n"
        "<b>Rules:</b>\n"
        "• Be respectful\n"
        "• No spam\n"
        "• Manage risk\n\n"
        "Enjoy! 💹"
    )


def birthday_text(name_html):
    return (
        f"🎂 <b>Happy Birthday {name_html}!</b> 🎉\n\n"
        "May your year be full of green pips, clean setups and big wins.\n"
        "Trade smart, risk small, win big.\n\n"
        f"— From {BRAND}"
    )


SUNDAY_TEXT = "💹 Happy New Week Traders! May your setups hit TP! Let's get those green pips!"
FRIDAY_TEXT = "🎉 Happy Weekend Traders! Take a break, review your trades and come back stronger!"


def new_month_text():
    now = datetime.now(WAT)
    return f"🗓️ Happy New Month - {now.strftime('%B %Y')}! Welcome to a month of Green Pips!"


# ------------------------------------------------------------------ MEMBER COMMANDS
async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE):
    add_group(update.effective_chat)
    await update.effective_message.reply_text(
        f"🤖 <b>{BRAND} Bot</b>\n\n"
        "I keep the community clean and send trading news alerts & greetings.\n\n"
        "• Links from members are auto-deleted\n"
        "• High-impact news alerts (WAT)\n"
        "• Use /commands to see what you can do\n"
        "• Use /rules to read the rules",
        parse_mode=ParseMode.HTML,
    )


async def cmd_commands(update: Update, context: ContextTypes.DEFAULT_TYPE):
    add_group(update.effective_chat)
    text = MEMBER_COMMANDS
    if await is_admin(update, context):
        text = ADMIN_COMMANDS + "\n\n" + MEMBER_COMMANDS
    await update.effective_message.reply_text(text, parse_mode=ParseMode.HTML)


async def cmd_rules(update: Update, context: ContextTypes.DEFAULT_TYPE):
    add_group(update.effective_chat)
    await update.effective_message.reply_text(RULES_TEXT, parse_mode=ParseMode.HTML)


async def cmd_setups(update: Update, context: ContextTypes.DEFAULT_TYPE):
    add_group(update.effective_chat)
    setups = load_json(SETUPS_FILE, [])[-5:]
    if not setups:
        await update.effective_message.reply_text("No setups saved yet.")
        return
    lines = ["📊 <b>Last setups</b>\n"]
    for i, s in enumerate(reversed(setups), 1):
        lines.append(f"{i}. <i>{esc(s.get('date', ''))}</i>\n{esc(s.get('text', ''))}\n")
    await update.effective_message.reply_text("\n".join(lines), parse_mode=ParseMode.HTML)


async def cmd_birthday(update: Update, context: ContextTypes.DEFAULT_TYPE):
    add_group(update.effective_chat)
    msg = update.effective_message
    if msg.reply_to_message and msg.reply_to_message.from_user:
        name = user_mention(msg.reply_to_message.from_user)
    elif context.args:
        name = esc(" ".join(context.args))
    else:
        name = user_mention(update.effective_user)
    await msg.reply_text(birthday_text(name), parse_mode=ParseMode.HTML)


# ------------------------------------------------------------------ ADMIN COMMANDS
@admin_only
async def cmd_announce(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.effective_message
    text = " ".join(context.args).strip() if context.args else ""
    if not text and msg.reply_to_message:
        text = (msg.reply_to_message.text or msg.reply_to_message.caption or "").strip()
    if not text:
        await msg.reply_text("Usage: /announce [message] or reply to a message.")
        return
    setups = load_json(SETUPS_FILE, [])
    setups.append({"text": text, "date": datetime.now(WAT).strftime("%Y-%m-%d %I:%M %p WAT")})
    save_json(SETUPS_FILE, setups[-20:])
    sent, total = await broadcast(
        context.bot, f"📢 <b>ANNOUNCEMENT</b>\n\n{esc(text)}\n\n— {BRAND}"
    )
    await msg.reply_text(f"✅ Sent to {sent}/{total} groups.")


@admin_only
async def cmd_pin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.effective_message
    if not await group_only(update):
        return
    if not msg.reply_to_message:
        await msg.reply_text("↩️ Reply to the message you want to pin.")
        return
    try:
        await context.bot.pin_chat_message(update.effective_chat.id, msg.reply_to_message.message_id)
        await msg.reply_text("📌 Pinned.")
    except Exception as e:
        await msg.reply_text(f"❌ Could not pin: {esc(e)}")


@admin_only
async def cmd_warn(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await group_only(update):
        return
    target = await get_target(update)
    if not target:
        return
    chat_id = update.effective_chat.id
    if await is_admin_id(context, chat_id, target.id):
        await update.effective_message.reply_text("❌ I can't warn an admin.")
        return
    warns = load_json(WARNS_FILE, {})
    key = f"{chat_id}:{target.id}"
    warns[key] = warns.get(key, 0) + 1
    save_json(WARNS_FILE, warns)
    await update.effective_message.reply_text(
        f"⚠️ {user_mention(target)} has been warned. Total warns: <b>{warns[key]}</b>",
        parse_mode=ParseMode.HTML,
    )


@admin_only
async def cmd_mute(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await group_only(update):
        return
    target = await get_target(update)
    if not target:
        return
    chat_id = update.effective_chat.id
    if await is_admin_id(context, chat_id, target.id):
        await update.effective_message.reply_text("❌ I can't mute an admin.")
        return
    try:
        await context.bot.restrict_chat_member(
            chat_id, target.id, ChatPermissions(can_send_messages=False)
        )
        await update.effective_message.reply_text(
            f"🔇 {user_mention(target)} has been muted.", parse_mode=ParseMode.HTML
        )
    except Exception as e:
        await update.effective_message.reply_text(f"❌ Could not mute: {esc(e)}")


@admin_only
async def cmd_unmute(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await group_only(update):
        return
    target = await get_target(update)
    if not target:
        return
    perms = ChatPermissions(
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
        can_invite_users=True,
        can_pin_messages=False,
        can_change_info=False,
    )
    try:
        await context.bot.restrict_chat_member(update.effective_chat.id, target.id, perms)
        await update.effective_message.reply_text(
            f"🔊 {user_mention(target)} has been unmuted.", parse_mode=ParseMode.HTML
        )
    except Exception as e:
        await update.effective_message.reply_text(f"❌ Could not unmute: {esc(e)}")


@admin_only
async def cmd_ban(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await group_only(update):
        return
    target = await get_target(update)
    if not target:
        return
    chat_id = update.effective_chat.id
    if await is_admin_id(context, chat_id, target.id):
        await update.effective_message.reply_text("❌ I can't ban an admin.")
        return
    try:
        await context.bot.ban_chat_member(chat_id, target.id)
        await update.effective_message.reply_text(
            f"🚫 {user_mention(target)} has been banned.", parse_mode=ParseMode.HTML
        )
    except Exception as e:
        await update.effective_message.reply_text(f"❌ Could not ban: {esc(e)}")


@admin_only
async def cmd_unban(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await group_only(update):
        return
    if not context.args or not context.args[0].lstrip("-").isdigit():
        await update.effective_message.reply_text("Usage: /unban [user_id]")
        return
    try:
        await context.bot.unban_chat_member(
            update.effective_chat.id, int(context.args[0]), only_if_banned=True
        )
        await update.effective_message.reply_text(f"✅ User {esc(context.args[0])} unbanned.")
    except Exception as e:
        await update.effective_message.reply_text(f"❌ Could not unban: {esc(e)}")


@admin_only
async def cmd_testwelcome(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.effective_message.reply_text(
        welcome_text(user_mention(update.effective_user)), parse_mode=ParseMode.HTML
    )


@admin_only
async def cmd_testnews(update: Update, context: ContextTypes.DEFAULT_TYPE):
    now = datetime.now(UTC)
    ev = test_event()
    await broadcast(context.bot, news_before_text(ev, now + timedelta(minutes=10), 10))
    ev["actual"] = "3.4%"
    await broadcast(context.bot, news_after_text(ev))
    await update.effective_message.reply_text("✅ Test news (BEFORE + AFTER) sent to all groups.")


@admin_only
async def cmd_testgreetings(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await broadcast(context.bot, SUNDAY_TEXT)
    await broadcast(context.bot, FRIDAY_TEXT)
    await broadcast(context.bot, new_month_text())
    await broadcast(context.bot, birthday_text("Trader"))
    await update.effective_message.reply_text("✅ Test greetings sent to all groups.")


# ------------------------------------------------------------------ NEWS ENGINE
NEWS_SOURCES = [
    "https://nfs.faireconomy.media/ff_calendar_thisweek.json",
    "https://www.forexfactory.com/ff_calendar_thisweek.json",
    "https://api.allorigins.win/raw?url=https://nfs.faireconomy.media/ff_calendar_thisweek.json",
    "https://api.codetabs.com/v1/proxy?quest=https://nfs.faireconomy.media/ff_calendar_thisweek.json",
    "https://corsproxy.io/?url=https%3A%2F%2Fnfs.faireconomy.media%2Fff_calendar_thisweek.json",
]
HTTP_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept": "application/json,text/plain,*/*",
}
CACHE_SECONDS = 300
NEWS_CACHE = {"data": None, "ts": 0.0, "source": None}

alerted_before = set()
alerted_after = set()


def fetch_news(force=False):
    """Blocking. Tries 5 sources in order, caches 5 minutes."""
    now = time.time()
    if not force and NEWS_CACHE["data"] is not None and now - NEWS_CACHE["ts"] < CACHE_SECONDS:
        return NEWS_CACHE["data"]

    for i, url in enumerate(NEWS_SOURCES, 1):
        try:
            r = requests.get(url, headers=HTTP_HEADERS, timeout=15)
            r.raise_for_status()
            data = r.json()
            if isinstance(data, dict):
                data = data.get("events") or data.get("data") or []
            if not isinstance(data, list) or not data:
                raise ValueError("empty or invalid JSON")
            NEWS_CACHE.update(data=data, ts=time.time(), source=i)
            log.info("NEWS OK: source %s succeeded, %s events fetched", i, len(data))
            return data
        except Exception as e:
            log.warning("NEWS FAIL: source %s failed: %s", i, e)

    log.error("NEWS: all 5 sources failed")
    # retry again in ~60s instead of hammering every 30s
    NEWS_CACHE["ts"] = now - (CACHE_SECONDS - 60)
    return NEWS_CACHE["data"] or []


def norm_impact(v):
    s = str(v or "").strip().lower()
    if s in ("3", "high"):
        return "High"
    if s in ("2", "medium"):
        return "Medium"
    if s in ("1", "low"):
        return "Low"
    return "Other"


def parse_date(s):
    s = str(s or "").strip()[:10]
    for fmt in ("%Y-%m-%d", "%m-%d-%Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None


def parse_time(s):
    s = str(s or "").strip().lower().replace(" ", "")
    if not s or "day" in s or "tentative" in s:
        return None
    for fmt in ("%I:%M%p", "%I%p", "%H:%M:%S", "%H:%M"):
        try:
            return datetime.strptime(s, fmt).time()
        except ValueError:
            continue
    return None


def event_times_utc(raw):
    """Return list of possible UTC datetimes. [] means skip (All Day etc)."""
    date_s = str(raw.get("date") or "").strip()
    time_s = str(raw.get("time") or "").strip()

    # ISO format with timezone offset (the real feed): exact
    if "T" in date_s:
        try:
            d = datetime.fromisoformat(date_s.replace("Z", "+00:00"))
            if d.tzinfo is not None:
                return [d.astimezone(UTC)]
            return _dedupe([d.replace(tzinfo=ET).astimezone(UTC), d.replace(tzinfo=UTC)])
        except Exception:
            return []

    d = parse_date(date_s)
    t = parse_time(time_s)
    if not d or not t:
        return []
    naive = datetime.co
