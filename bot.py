import logging
import requests
import asyncio
from datetime import datetime, timezone, timedelta
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, ChatMemberHandler, ContextTypes, filters
import os
from flask import Flask
import threading

app_web = Flask(__name__)
@app_web.route('/')
def home(): return "EMMAKELLYFX Bot is Alive!"
def run_web(): app_web.run(host="0.0.0.0", port=10000)
threading.Thread(target=run_web, daemon=True).start()

BOT_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))
GROUP_ID = os.getenv("GROUP_ID")

logging.basicConfig(level=logging.INFO)
WAT = timezone(timedelta(hours=1))
LAST_ALERTS = set()
LAST_REPORTS = set()
MAJORS = ["USD", "GBP", "EUR", "JPY", "AUD", "NZD", "CAD", "CHF"]

def is_owner(uid): return uid == ADMIN_ID

def format_before_alert(currency, event, wat_time_str, minutes_left):
    return f"""EMMAKELLYFX
🚨 HIGH-IMPACT FX NEWS ALERT
Currency: {currency}
Event: {event}
Scheduled: today, {wat_time_str} (WAT)
Status: {minutes_left} MINUTES until release
trade with caution"""

def format_after_report(currency, event, actual, forecast, previous, wat_time_str):
    return f"""EMMAKELLYFX
📊 HIGH-IMPACT NEWS RESULT
Currency: {currency}
Event: {event}
Actual: {actual}
Forecast: {forecast}
Previous: {previous}
Released: today, {wat_time_str} (WAT)
Volatility Expected!"""

def get_news():
    try:
        data = requests.get("https://nfs.faireconomy.media/ff_calendar_thisweek.json", timeout=20).json()
        return [n for n in data if n.get("impact") == "High" and n.get("country") in MAJORS]
    except: return []

# ===== WELCOME - 2 METHODS TO FORCE IT TO SHOW =====
async def welcome_via_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Method 1: via new_chat_members service message"""
    try:
        print(f"WELCOME TRIGGERED via message: {update.message.new_chat_members}")
        for member in update.message.new_chat_members:
            if member.is_bot: continue
            text = f"""🎉 Welcome "{member.first_name}" to EMMAKELLYFX Trading Community!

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
            await context.bot.send_message(chat_id=update.effective_chat.id, text=text)
            print(f"Sent welcome to {member.first_name}")
    except Exception as e:
        print(f"Welcome message error: {e}")

async def welcome_via_chat_member(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Method 2: via chat_member update - this one works even if service messages are hidden"""
    try:
        print(f"WELCOME TRIGGERED via chat_member")
        chat_member = update.chat_member
        # If someone joined (old status left/kicked, new status member)
        if chat_member.new_chat_member.status in ["member", "administrator"] and chat_member.old_chat_member.status in ["left", "kicked"]:
            member = chat_member.new_chat_member.user
            if member.is_bot: return
            text = f"""🎉 Welcome "{member.first_name}" to EMMAKELLYFX Trading Community!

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
            await context.bot.send_message(chat_id=chat_member.chat.id, text=text)
            print(f"Sent welcome via chat_member to {member.first_name}")
    except Exception as e:
        print(f"Welcome chat_member error: {e}")

async def check(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.message.text: return
    t = update.message.text.lower()
    if "http" in t or "t.me" in t or "www." in t:
        if update.effective_user.id != ADMIN_ID:
            try:
                admins = await context.bot.get_chat_administrators(update.effective_chat.id)
                if update.effective_user.id not in [a.user.id for a in admins]:
                    await update.message.delete()
            except: pass

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update.effective_user.id):
        await update.message.reply_text("❌ Only Owner can control bot!")
        return
    await update.message.reply_text("EMMAKELLYFX Bot Active ✅\n/testnews - Test news\n/testwelcome - Test welcome\nYou are ONLY controller 🔒")

async def testnews(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update.effective_user.id): 
        await update.message.reply_text("❌ Only Owner!"); return
    await context.bot.send_message(chat_id=update.effective_chat.id, text="Before test:\n" + format_before_alert("USD","NFP TEST","08:30 AM",15))
    await asyncio.sleep(1)
    await context.bot.send_message(chat_id=update.effective_chat.id, text="After test:\n" + format_after_report("USD","NFP TEST","210K","180K","190K","08:30 AM"))

async def testwelcome(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update.effective_user.id): 
        await update.message.reply_text("❌ Only Owner!"); return
    await context.bot.send_message(chat_id=update.effective_chat.id, text='🎉 Welcome "Test User" to EMMAKELLYFX Trading Community!\n\n📋 Rules: Be respectful, No spam, No porn/scam\n\nEnjoy your stay! 🎉')

async def before_checker(context: ContextTypes.DEFAULT_TYPE):
    now = datetime.now(timezone.utc)
    for item in get_news():
        try:
            ds = f"{item.get('date')} {item.get('time')}"
            et = None
            for fmt in ("%m-%d-%Y %H:%M:%S","%m-%d-%Y %H:%M"):
                try: et=datetime.strptime(ds.strip(),fmt).replace(tzinfo=timezone.utc); break
                except: continue
            if not et: continue
            diff=(et-now).total_seconds()/60
            uid=f"before_{item.get('title')}_{item.get('date')}"
            if 10<=diff<=15 and uid not in LAST_ALERTS:
                LAST_ALERTS.add(uid)
                wat=et.astimezone(WAT).strftime("%I:%M %p")
                chat=int(GROUP_ID) if GROUP_ID else ADMIN_ID
                await context.bot.send_message(chat_id=chat, text=format_before_alert(item.get('country'),item.get('title'),wat,int(diff)))
        except: continue

async def after_checker(context: ContextTypes.DEFAULT_TYPE):
    now=datetime.now(timezone.utc)
    for item in get_news():
        try:
            actual=str(item.get('actual') or '').strip()
            if not actual: continue
            ds=f"{item.get('date')} {item.get('time')}"
            et=None
            for fmt in ("%m-%d-%Y %H:%M:%S","%m-%d-%Y %H:%M"):
                try: et=datetime.strptime(ds.strip(),fmt).replace(tzinfo=timezone.utc); break
                except: continue
            if not et: continue
            diff=(now-et).total_seconds()/60
            uid=f"after_{item.get('title')}_{actual}"
            if 0<=diff<=10 and uid not in LAST_REPORTS:
                LAST_REPORTS.add(uid)
                wat=et.astimezone(WAT).strftime("%I:%M %p")
                chat=int(GROUP_ID) if GROUP_ID else ADMIN_ID
                await context.bot.send_message(chat_id=chat, text=format_after_report(item.get('country'),item.get('title'),item.get('actual'),item.get('forecast'),item.get('previous'),wat))
        except: continue

def main():
    app = ApplicationBuilder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("testnews", testnews))
    app.add_handler(CommandHandler("testwelcome", testwelcome))
    
    # 2 WELCOME HANDLERS - THIS FIXES IT
    app.add_handler(MessageHandler(filters.StatusUpdate.NEW_CHAT_MEMBERS, welcome_via_message))
    app.add_handler(ChatMemberHandler(welcome_via_chat_member, ChatMemberHandler.CHAT_MEMBER))
    
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, check))
    app.job_queue.run_repeating(before_checker, interval=60, first=10)
    app.job_queue.run_repeating(after_checker, interval=60, first=30)
    print(f"Bot running OWNER ONLY: {ADMIN_ID} - Welcome double-locked")
    app.run_polling()

if __name__ == "__main__": main()
