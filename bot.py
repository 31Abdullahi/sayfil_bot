from flask import Flask
import threading
app = Flask(__name__)
@app.route('/')
def home(): return "Bot is Alive!"
def run_web(): app.run(host='0.0.0.0', port=10000)
threading.Thread(target=run_web, daemon=True).start()
import logging
from datetime import datetime, timezone, timedelta
from telegram import Update, ChatPermissions
from telegram.ext import (
    ApplicationBuilder,
    ContextTypes,
    CommandHandler,
    MessageHandler,
    filters,
)
import requests
import os

# Enable logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

# Fetch token from environment variable securely (fallback to placeholder if local)
TOKEN = os.getenv("TOKEN", "PUT_YOUR_TOKEN_HERE")

# Global states for Auto-News, active broadcast chats, and duplicate prevention
ACTIVE_CHATS = set()
LAST_SENT = set()


# ==========================================
# 1. WELCOME & GOODBYE SYSTEM
# ==========================================
async def welcome_new(update: Update, context: ContextTypes.DEFAULT_TYPE):
    for member in update.message.new_chat_members:
        if member.id == context.bot.id:
            continue
        chat_title = update.effective_chat.title
        name = member.first_name
        text = f"Welcome {name}! 🎉 to {chat_title}, read pinned 📌, use /news for high news"
        await update.message.reply_text(text)


async def goodbye(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.left_chat_member:
        name = update.message.left_chat_member.first_name
        logger.info(f"Member left: {name}")


# ==========================================
# 2. ANTI-LINK / ANTI-SPAM SYSTEM
# ==========================================
async def check_link(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.message.text:
        return

    message_text = update.message.text.lower()
    link_indicators = ["http://", "https://", "t.me/", "telegram.me", "www."]

    if any(indicator in message_text for indicator in link_indicators):
        chat = update.effective_chat
        user = update.effective_user

        try:
            admins = await context.bot.get_chat_administrators(chat.id)
            admin_ids = [admin.user.id for admin in admins]

            if user.id not in admin_ids:
                await update.message.delete()
                warning = await chat.send_message(
                    f"Links not allowed for non-admins ❌, @{user.username or user.first_name}"
                )
                context.job_queue.run_once(
                    delete_message_job, 5, data=warning
                )
        except Exception as e:
            logger.error(
                f"Failed to check admin status or delete message: {e}"
            )


async def delete_message_job(context: ContextTypes.DEFAULT_TYPE):
    job = context.job
    try:
        await context.bot.delete_message(
            chat_id=job.data.chat_id, message_id=job.data.message_id
        )
    except Exception:
        pass


# ==========================================
# 3. MODERATION COMMANDS
# ==========================================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Bot is active and running moderation & news features! 🚀"
    )


async def ban(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message.reply_to_message:
        await update.message.reply_text(
            "Please reply to the user you want to ban."
        )
        return
    chat_id = update.effective_chat.id
    user_to_ban = update.message.reply_to_message.from_user.id
    try:
        await context.bot.ban_chat_member(chat_id, user_to_ban)
        await update.message.reply_text(
            f"User {update.message.reply_to_message.from_user.first_name} has been banned. 🔨"
        )
    except Exception as e:
        await update.message.reply_text(f"Failed to ban user: {e}")


async def unban(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Please provide the User ID to unban.")
        return
    chat_id = update.effective_chat.id
    try:
        user_id = int(context.args[0])
        await context.bot.unban_chat_member(chat_id, user_id, only_if_banned=True)
        await update.message.reply_text(
            f"User with ID {user_id} has been unbanned. ✅"
        )
    except Exception as e:
        await update.message.reply_text(f"Failed to unban user: {e}")


async def mute(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message.reply_to_message:
        await update.message.reply_text(
            "Please reply to the user you want to mute."
        )
        return
    chat_id = update.effective_chat.id
    user_to_mute = update.message.reply_to_message.from_user.id
    try:
        permissions = ChatPermissions(can_send_messages=False)
        await context.bot.restrict_chat_member(
            chat_id, user_to_mute, permissions=permissions
        )
        await update.message.reply_text(
            f"User {update.message.reply_to_message.from_user.first_name} has been muted. 🔇"
        )
    except Exception as e:
        await update.message.reply_text(f"Failed to mute user: {e}")


async def unmute(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message.reply_to_message:
        await update.message.reply_text(
            "Please reply to the user you want to unmute."
        )
        return
    chat_id = update.effective_chat.id
    user_to_unmute = update.message.reply_to_message.from_user.id
    try:
        permissions = ChatPermissions(
            can_send_messages=True,
            can_send_media_messages=True,
            can_send_polls=True,
            can_send_other_messages=True,
            can_add_web_page_previews=True,
        )
        await context.bot.restrict_chat_member(
            chat_id, user_to_unmute, permissions=permissions
        )
        await update.message.reply_text(
            f"User {update.message.reply_to_message.from_user.first_name} has been unmuted. 🔊"
        )
    except Exception as e:
        await update.message.reply_text(f"Failed to unmute user: {e}")


async def pin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message.reply_to_message:
        await update.message.reply_text(
            "Please reply to the message you want to pin."
        )
        return
    try:
        await context.bot.pin_chat_message(
            chat_id=update.effective_chat.id,
            message_id=update.message.reply_to_message.message_id,
        )
        await update.message.reply_text("Message pinned! 📌")
    except Exception as e:
        await update.message.reply_text(f"Failed to pin message: {e}")


async def unpin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        await context.bot.unpin_chat_message(chat_id=update.effective_chat.id)
        await update.message.reply_text("Latest pinned message unpinned! 🔓")
    except Exception as e:
        await update.message.reply_text(f"Failed to unpin message: {e}")


# ==========================================
# 4. HIGH IMPACT NEWS SYSTEM
# ==========================================
def fetch_high_impact_news():
    try:
        response = requests.get(
            "https://nfs.faireconomy.media/ff_calendar_thisweek.json", timeout=10
        )
        if response.status_code == 200:
            data = response.json()
            return [item for item in data if item.get("impact") == "High"]
    except Exception as e:
        logger.error(f"Error fetching economic calendar: {e}")
    return []


async def news_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    high_news = fetch_high_impact_news()
    if not high_news:
        await update.message.reply_text(
            "No high impact news found for this week."
        )
        return

    next_7 = high_news[:7]
    msg = "📊 **Next High Impact Economic News:**\n\n"
    for item in next_7:
        msg += f"• **{item.get('date')}** | {item.get('country')} - {item.get('title')}\n"

    await update.message.reply_text(msg, parse_mode="Markdown")


async def autonews_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    if chat_id in ACTIVE_CHATS:
        ACTIVE_CHATS.remove(chat_id)
        await update.message.reply_text(
            "Auto-News alerts have been toggled OFF 🔴 for this chat."
        )
    else:
        ACTIVE_CHATS.add(chat_id)
        await update.message.reply_text(
            "Auto-News alerts have been toggled ON 🟢 for this chat."
        )


async def check_news(context: ContextTypes.DEFAULT_TYPE):
    if not ACTIVE_CHATS:
        return

    high_news = fetch_high_impact_news()
    now = datetime.now(timezone.utc)

    for item in high_news:
        news_id = f"{item.get('date')}_{item.get('title')}"
        if news_id in LAST_SENT:
            continue

        date_str = item.get("date")
        if not date_str:
            continue

        try:
            # Parse ISO timestamp from API
            event_time = datetime.fromisoformat(date_str)
            time_diff = (event_time - now).total_timedelta / 60 if hasattr((event_time - now), 'total_timedelta') else (event_time - now).total_seconds() / 60

            # If event is within next 90 minutes and not in the past
            if 0 <= time_diff <= 90:
                mins_left = int(time_diff)
                alert_text = f"🚨 HIGH IMPACT IN {mins_left} MIN! {item.get('country')} {item.get('title')}"
                
                for chat_id in ACTIVE_CHATS:
                    try:
                        await context.bot.send_message(chat_id=chat_id, text=alert_text)
                    except Exception as e:
                        logger.error(f"Failed to send autonews to chat {chat_id}: {e}")
                
                LAST_SENT.add(news_id)
        except Exception as e:
            logger.error(f"Error parsing news date format: {e}")


# ==========================================
# 5. MAIN APPLICATION SETUP
# ==========================================
def main():
    print("Bot starting...")
    app = ApplicationBuilder().token(TOKEN).build()

    # Handlers: Welcome/Goodbye
    app.add_handler(
        MessageHandler(filters.StatusUpdate.NEW_CHAT_MEMBERS, welcome_new)
    )
    app.add_handler(
        MessageHandler(filters.StatusUpdate.LEFT_CHAT_MEMBER, goodbye)
    )

    # Handlers: Anti-Link / Anti-Spam
    app.add_handler(
        MessageHandler(filters.TEXT & (~filters.COMMAND), check_link)
    )

    # Handlers: Moderation Commands
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("ban", ban))
    app.add_handler(CommandHandler("unban", unban))
    app.add_handler(CommandHandler("mute", mute))
    app.add_handler(CommandHandler("unmute", unmute))
    app.add_handler(CommandHandler("pin", pin))
    app.add_handler(CommandHandler("unpin", unpin))

    # Handlers: News Commands
    app.add_handler(CommandHandler("news", news_command))
    app.add_handler(CommandHandler("autonews", autonews_command))

    # Job Queue Registration
    job_queue = app.job_queue
    job_queue.run_repeating(check_news, interval=600, first=10)

    # Start Polling
    app.run_polling()


if __name__ == "__main__":
    main()
    
