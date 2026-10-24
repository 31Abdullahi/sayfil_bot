from flask import Flask
import threading
import logging
import requests
import os
from datetime import datetime, timezone, timedelta
from telegram import Update, ChatPermissions
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, ContextTypes, filters

# ===== RENDER WEB SERVICE FIX =====
app_web = Flask(__name__)
@app_web.route('/')
def home():
    return "EMMAKELLYFX Bot is Alive!"

def run_web():
    app_web.run(host='0.0.0.0', port=10000)

threading.Thread(target=run_web, daemon=True).start()

# ===== ENV VARS =====
BOT_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = os.getenv("ADMIN_ID")
if ADMIN_ID:
    ADMIN_ID = int(ADMIN_ID)
else:
    ADMIN_ID = 0

if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN not set!")

logging.basicConfig(level=logging.INFO)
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
        name = m.first_name
        text = f'Welcome "{name}" to EMMAKELLYFX Trading Community!\n\nCommunity Rules:\n * Be respectful\n * No spam or advertising\n * No porn or NSFW\n * No scams\n * Use English or Pidgin\n\nTrading Etiquette:\n- Share knowledge\n- Discuss responsibly\n- Manage risk\nEnjoy your stay!'
        await update.message.reply_text(text)

async def goodbye(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.left_chat_member:
        await update.message.reply_text(f"Goodbye {update.message.left_chat_member.first_name}")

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
    user_name = update.effective_user.first_name

    if any(x in text for x in ["http://", "https://", "t.me/", "telegram.me", "www.", ".com", ".ng"]):
        try:
            admins = await context.bot.get_chat_administrators(chat_id)
            admin_ids = [a.user.id for a in admins]
            if user_id not in admin_ids:
                await update.message.delete()
                warn = await context.bot.send_message(chat_id, f"Warning {user_name}, only admins can send links!")
                context.job_queue.run_once(delete_warn, 8, chat_id=chat_id, data=warn.message_id)
                try:
                    await context.bot.send_message(ADMIN_ID, f"Link blocked in group from {user_name}")
                except:
                    pass
                return
        except:
            pass

    for word in BULLY_WORDS:
        if word in text:
            try:
                warn = await update.message.reply_text(f"Warning {user_name}! Be respectful. No bullying allowed.")
                context.job_queue.run_once(delete_warn, 10, chat_id=chat_id, data=warn.message_id)
            except:
                pass
            break

async def protect_owner(context, chat_id, target_id):
    if target_id == ADMIN_ID:
        try:
            await context.bot.send_message(ADMIN_ID, "ALERT Someone tried to ban/mute you!")
        except:
            pass
        return True
    return False

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("EMMAKELLYFX Bot Active\n/ban /unban /mute /unmute /pin /unpin /news /autonews")

async def ban(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message.reply_to_message:
        return await update.message.reply_text("Reply to user to ban")
    target = update.message.reply_to_message.from_user
    if await protect_owner(context, update.effective_chat.id, target.id):
        return await update.message.reply_text("Cannot ban Owner!")
    try:
        await context.bot.ban_chat_member(update.effective_chat.id, target.id)
        await update.message.reply_text(f"Banned {target.first_name}")
    except Exception as e:
        await update.message.reply_text(f"Error {e}")

async def unban(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        return await update.message.reply_text("Use /unban user_id")
    try:
        await context.bot.unban_chat_member(update.effective_chat.id, int(context.args[0]))
        await update.message.reply_text("Unbanned")
    except Exception as e:
        await update.message.reply_text(f"Error {e}")

async def mute(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message.reply_to_message:
        return await update.message.reply_text("Reply to user to mute")
    target = update.message.reply_to_message.from_user
    if await protect_owner(context, update.effective_chat.id, target.id):
        return await update.message.reply_text("Cannot mute Owner!")
    try:
        await context.bot.restrict_chat_member(update.effective_chat.id, target.id, ChatPermissions(can_send_messages=False))
        await update.message.reply_text(f"Muted {target.first_name}")
    except Exception as e:
        await update.message.reply_text(f"Error {e}")

async def unmute(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message.reply_to_message:
        return await update.message.reply_text("Reply to user to unmute")
    try:
        await context.bot.restrict_chat_member(update.effective_chat.id, update.message.reply_to_message.from_user.id, ChatPermissions(can_send_messages=True, can_send_media_messages=True, can_send_other_messages=True, can_add_web_page_previews=True))
        await update.message.reply_text("Unmuted")
    except Exception as e:
        await update.message.reply_text(f"Error {e}")

async def pin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message.reply_to_message:
        return await update.message.reply_text("Reply to message to pin")
    try:
        await context.bot.pin_chat_message(update.effective_chat.id, update.message.reply_to_message.message_id)
        await update.message.reply_text("Pinned")
    except Exception as e:
        await update.message.reply_text(f"Error {e}")

async def unpin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        await context.bot.unpin_all_chat_messages(update.effective_chat.id)
        await update.message.reply_text("Unpinned")
    except Exception as e:
        await update.message.reply_text(f"Error {e}")

async def news_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    high = get_high_news()
    if not high:
        return await update.message.reply_text("No high impact news today.")
    msg = ""
    for n in high[:5]:
        try:
            dt_str = f"{n.get('date')} {n.get('time')}"
            event_time = None
            for fmt in ("%m-%d-%Y %H:%M:%S", "%m-%d-%Y %H:%M"):
                try:
                    event_time = datetime.strptime(dt_str.strip(), fmt).replace(tzinfo=timezone.utc).astimezone(WAT)
                    break
                except:
                    continue
            if not event_time:
                continue
            time_str = event_time.strftime("%I:%M %p")
            msg += f"EMMAKELLYFX\nHIGH-IMPACT ALERT\nCurrency: {n.get('country')}\nEvent: {n.get('title')}\nTime: {time_str} WAT\n\n"
        except:
            pass
    await update.message.reply_text(msg[:4000] if msg else "No news parsed.")

async def autonews_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    AUTO_NEWS_ENABLED[chat_id] = not AUTO_NEWS_ENABLED.get(chat_id, False)
    status = "ON" if AUTO_NEWS_ENABLED[chat_id] else "OFF"
    await update.message.reply_text(f"Auto news is now {status}")

async def check_news(context: ContextTypes.DEFAULT_TYPE):
    high = get_high_news()
    if not high:
        return
    now_utc = datetime.now(timezone.utc)
    for item in high:
        try:
            dt_str = f"{item.get('date')} {item.get('time')}"
            event_time = None
            for fmt in ("%m-%d-%Y %H:%M:%S", "%m-%d-%Y %H:%M"):
                try:
                    event_time = datetime.strptime(dt_str.strip(), fmt).replace(tzinfo=timezone.utc)
                    break
                except:
                    continue
            if not event_time:
                continue
            diff = (event_time - now_utc).total_seconds() / 60
            uid = f"{item.get('title')}_{item.get('date')}_{item.get('time')}"
            if 10 <= diff <= 16 and uid not in LAST_SENT:
                LAST_SENT.add(uid)
                wat_time = event_time.astimezone(WAT)
                time_str = wat_time.strftime("%I:%M %p")
                alert_msg = f"EMMAKELLYFX\nHIGH-IMPACT ALERT\nCurrency: {item.get('country')}\nEvent: {item.get('title')}\nTime: {time_str} WAT\nStatus: {int(diff)} MIN until release\ntrade with caution"
                for cid, enabled in AUTO_NEWS_ENABLED.items():
                    if enabled:
                        try:
                            await context.bot.send_message(cid, alert_msg)
                        except:
                            pass
        except:
           
