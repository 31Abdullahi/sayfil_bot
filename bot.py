import logging
import requests
import asyncio
from datetime import datetime, timezone, timedelta
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, ContextTypes, filters
import os
from flask import Flask
import threading

app_web = Flask(__name__)
@app_web.route('/')
def home():
    return "EMMAKELLYFX Bot is Alive!"
def run_web():
    app_web.run(host="0.0.0.0", port=10000)
threading.Thread(target=run_web, daemon=True).start()

BOT_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))
GROUP_ID = os.getenv("GROUP_ID")

logging.basicConfig(level=logging.INFO)
WAT = timezone(timedelta(hours=1))
LAST_ALERTS = set()
LAST_REPORTS = set()
MAJORS = ["USD", "GBP", "EUR", "JPY", "AUD", "NZD", "CAD", "CHF"]

# ===== TEMPLATES =====
def format_before_alert(currency, event, wat_time_str, minutes_left):
    return f"""EMMAKELLYFX
🚨 HIGH-IMPACT FX NEWS ALERT
Macro release in 15 minutes.
Manage open positions now.
Currency: {currency}
Event: {event}
Scheduled: today, {wat_time_str} (WAT)
Status: {minutes_left} MINUTES until release
Source: TradingEconomics
trade with caution"""

def format_after_report(currency, event, actual, forecast, previous, wat_time_str):
    verdict = ""
    try:
        if actual and forecast:
            verdict = "📈 Bullish" if str(actual) > str(forecast) else "📉 Bearish"
    except:
        verdict = ""
    return f"""EMMAKELLYFX
📊 HIGH-IMPACT NEWS RESULT
News Released!
Currency: {currency}
Event: {event}
Actual: {actual or 'N/A'}
Forecast: {forecast or 'N/A'}
Previous: {previous or 'N/A'}
Released: today, {wat_time_str} (WAT)
{verdict}
Source: TradingEconomics
Volatility Expected!"""

def get_news():
    try:
        url = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"
        data = requests.get(url, timeout=20).json()
        return [n for n in data if n.get("impact") == "High" and n.get("country") in MAJORS]
    except:
        return []

async def welcome(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        members = update.message.new_chat_members
        if not members:
            return
        for m in members:
            if m.is_bot:
                continue
            await update.message.reply_text(f'🎉 Welcome "{m.first_name}" to EMMAKELLYFX Trading Community!\n\n📋 Community Rules:\n * Be respectful to all members\n * No spam or advertising\n * No pornography or NSFW content\n * No scams or fake signals\n * Use English or Nigerian Pidgin\n\n💡 Trading Etiquette:\n• Share knowledge and help others\n• Discuss markets responsibly\n• Manage your risk\n\nEnjoy your stay! 🎉')
            print(f"Welcomed {m.first_name}")
    except Exception as e:
        print(f"Welcome error: {e}")
async def check(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.message.text:
        return
    text = update.message.text.lower()
    if "http://" in text or "https://" in text or "t.me/" in text or "www." in text:
        try:
            admins = await context.bot.get_chat_administrators(update.effective_chat.id)
            if update.effective_user.id not in [a.user.id for a in admins]:
                await update.message.delete()
                await context.bot.send_message(update.effective_chat.id, f"⚠️ @{update.effective_user.first_name}, only admins can send links!")
        except:
            pass

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("EMMAKELLYFX Bot Active ✅\n/testnews - Test news\n/testwelcome - Test welcome")

# ===== TEST COMMANDS =====
async def testnews(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg1 = format_before_alert("USD", "Non-Farm Payrolls (TEST)", "08:30 AM", 15)
    msg2 = format_after_report("USD", "Non-Farm Payrolls (TEST)", "210K", "180K", "190K", "08:30 AM")
    await update.message.reply_text("Testing BEFORE alert...")
    await update.message.reply_text(msg1)
    await asyncio.sleep(1)
    await update.message.reply_text("Testing AFTER report...")
    await update.message.reply_text(msg2)

async def testwelcome(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(f'🎉 Welcome "Test User" to EMMAKELLYFX Trading Community!\n📋 Community Rules:\n * Be respectful to all members\n * No spam or advertising\n * No pornography or NSFW content\n * No scams or fake signals\n * Use English or Nigerian Pidgin\n💡 Trading Etiquette:\n• Share knowledge and help others\n• Discuss markets responsibly\n• Manage your risk\nEnjoy your stay! 🎉')

# ===== AUTO CHECKERS =====
async def before_checker(context: ContextTypes.DEFAULT_TYPE):
    news_list = get_news()
    now_utc = datetime.now(timezone.utc)
    for item in news_list:
        try:
            date_str = f"{item.get('date')} {item.get('time')}"
            event_time = None
            for fmt in ("%m-%d-%Y %H:%M:%S", "%m-%d-%Y %H:%M"):
                try:
                    event_time = datetime.strptime(date_str.strip(), fmt).replace(tzinfo=timezone.utc)
                    break
                except:
                    continue
            if not event_time:
                continue
            diff = (event_time - now_utc).total_seconds() / 60
            uid = f"before_{item.get('title')}_{item.get('date')}_{item.get('time')}"
            if 10 <= diff <= 15 and uid not in LAST_ALERTS:
                LAST_ALERTS.add(uid)
                wat_str = event_time.astimezone(WAT).strftime("%I:%M %p")
                msg = format_before_alert(item.get('country'), item.get('title'), wat_str, int(diff))
                chat = int(GROUP_ID) if GROUP_ID else ADMIN_ID
                await context.bot.send_message(chat_id=chat, text=msg)
        except:
            continue

async def after_checker(context: ContextTypes.DEFAULT_TYPE):
    news_list = get_news()
    now_utc = datetime.now(timezone.utc)
    for item in news_list:
        try:
            actual = str(item.get('actual') or '').strip()
            if not actual:
                continue
            date_str = f"{item.get('date')} {item.get('time')}"
            event_time = None
            for fmt in ("%m-%d-%Y %H:%M:%S", "%m-%d-%Y %H:%M"):
                try:
                    event_time = datetime.strptime(date_str.strip(), fmt).replace(tzinfo=timezone.utc)
                    break
                except:
                    continue
            if not event_time:
                continue
            diff = (now_utc - event_time).total_seconds() / 60
            uid = f"after_{item.get('title')}_{item.get('date')}_{item.get('time')}_{actual}"
            if 0 <= diff <= 10 and uid not in LAST_REPORTS:
                LAST_REPORTS.add(uid)
                wat_str = event_time.astimezone(WAT).strftime("%I:%M %p")
                msg = format_after_report(item.get('country'), item.get('title'), item.get('actual'), item.get('forecast'), item.get('previous'), wat_str)
                chat = int(GROUP_ID) if GROUP_ID else ADMIN_ID
                await context.bot.send_message(chat_id=chat, text=msg)
        except:
            continue

def main():
    app = ApplicationBuilder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("testnews", testnews))
    app.add_handler(CommandHandler("testwelcome", testwelcome))
    app.add_handler(MessageHandler(filters.StatusUpdate.NEW_CHAT_MEMBERS, welcome))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, check))
    app.job_queue.run_repeating(before_checker, interval=60, first=10)
    app.job_queue.run_repeating(after_checker, interval=60, first=30)
    print("EMMAKELLYFX Bot starting...")
    app.run_polling()

if __name__ == "__main__":
    main()
