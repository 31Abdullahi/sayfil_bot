from flask import Flask
import threading
import logging
import requests
import asyncio
import os
from datetime import datetime, timezone, timedelta
from telegram import Update, ChatPermissions
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, ContextTypes, filters

# ===== RENDER WEB SERVICE FIX (FAKE WEBSITE) =====
app_web = Flask(__name__)
@app_web.route('/')
def home(): return "EMMAKELLYFX Bot is Alive!"

def run_web():
    app_web.run(host='0.0.0.0', port=10000)

threading.Thread(target=run_web, daemon=True).start()
# ===============================================

# ===== READ FROM RENDER KEY/VALUE (SAFE) =====
BOT_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = os.getenv("ADMIN_ID")
if ADMIN_ID:
    ADMIN_ID = int(ADMIN_ID)
else:
    ADMIN_ID = 0

if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN not set in Render Environment Variables!")

logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)
logger = logging.getLogger(__name__)

LAST_SENT = set()
AUTO_NEWS_ENABLED = {}
WAT = timezone(timedelta(hours=1))
BULLY_WORDS = ["fuck you", "idiot", "stupid", "mumu", "ode", "bastard", "fool", "dumb", "useless", "scam you", "you dey craze", "olodo", "fuck", "bitch", "asshole"]

def get_high_news():
    try:
        r = requests.get("https://nfs.faireconomy.media/ff_calendar_thisweek.json", timeout=15)
        return [n for n in r.json() if n.get("impact") == "High"]
    except:
        return []

async def welcome_new(update: Update, context: ContextTypes.DEFAULT_TYPE):
    for m in update.message.new_chat_members:
        text = """🎉 Welcome "{m.first_name}" to EMMAKELLYFX Trading Community!
📋 Community Rules:
 * Be respectful to all members
 * No spam or advertising
 * No pornography or NSFW content
 * No scams or fake signals
 * Use English or Nigerian Pidgin
💡 Trading Etiquette:
• Share knowledge and help others
• Discuss markets responsibly
• Manage your risk
Enjoy your stay! 🎉"""
        await update.message.reply_text(text)

async def goodbye(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.left_chat_member:
        await update.message.reply_text(f"Goodbye {update.message.left_chat_member.first_name} 👋")

async def delete_warn(context):
    try:
        await context.bot.delete_message(context.job.chat_id, context.job.data)
    except:
        pass

async def check_messages(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.message.text:
        return
    text = update.message.text.lower()
    user_id = update.effective_user.id
    chat_id = update.effective_chat.id

    # 1. ANTI-LINK - only admins
    if any(x in text for x in ["http://", "https://", "t.me/", "telegram.me", "www.", ".com", ".ng"]):
        try:
            admins = await context.bot.get_chat_administrators(chat_id)
            admin_ids = [a.user.id for a in admins]
            if user_id not in admin_ids:
                await update.message.delete()
                warn = await context.bot.send_message(chat_id, f"⚠️ @{update.effective_user.username or update.effective_user.firstf"Failed to send autonews to chat {chat_id}: {e}")
                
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
    
