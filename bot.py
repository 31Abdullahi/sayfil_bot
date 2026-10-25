import os, requests, asyncio
from datetime import datetime, timezone, timedelta
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, ContextTypes, filters
from flask import Flask
import threading

# Keep Render alive
Flask(__name__).route('/')(lambda: "Bot Alive")
threading.Thread(target=lambda: Flask(__name__).run(host="0.0.0.0", port=10000), daemon=True).start()

TOKEN = os.getenv("BOT_TOKEN")
OWNER = int(os.getenv("ADMIN_ID", "0"))
GROUP = os.getenv("GROUP_ID")

WAT = timezone(timedelta(hours=1))

# Only you can use bot
def only_owner(uid): return uid == OWNER

# Welcome wey all go see
async def welcome(update: Update, context: ContextTypes.DEFAULT_TYPE):
    for m in update.message.new_chat_members:
        if m.is_bot: continue
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text=f'🎉 Welcome "{m.first_name}" to EMMAKELLYFX!\n\n📋 Rules: No spam, No porn, Be respectful\n\nEnjoy! 🎉'
        )

# Block links if not admin
async def block_link(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.message.text: return
    t = update.message.text.lower()
    if "http" in t or "t.me" in t or "www." in t:
        if update.effective_user.id != OWNER:
            try:
                await update.message.delete()
                await context.bot.send_message(update.effective_chat.id, f"⚠️ @{update.effective_user.first_name} links not allowed!")
            except: pass

# Commands - Only you
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not only_owner(update.effective_user.id):
        await update.message.reply_text("❌ Only Owner can use bot!")
        return
    await update.message.reply_text("Bot Active ✅ You are the only controller 🔒")

async def testwelcome(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not only_owner(update.effective_user.id): return
    await context.bot.send_message(update.effective_chat.id, text='🎉 Welcome "Test User" to EMMAKELLYFX! Enjoy! 🎉')

async def testnews(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not only_owner(update.effective_user.id): return
    await context.bot.send_message(update.effective_chat.id, text="EMMAKELLYFX\n🚨 TEST NEWS ALERT\nUSD NFP in 15 mins!")

# News checker
async def check_news(context: ContextTypes.DEFAULT_TYPE):
    try:
        data = requests.get("https://nfs.faireconomy.media/ff_calendar_thisweek.json", timeout=15).json()
        now = datetime.now(timezone.utc)
        for item in data:
            if item.get("impact") != "High": continue
            if item.get("country") not in ["USD","GBP","EUR","JPY"]: continue
            ds = f"{item.get('date')} {item.get('time')}"
            try: et = datetime.strptime(ds, "%m-%d-%Y %H:%M:%S").replace(tzinfo=timezone.utc)
            except: continue
            diff = (et - now).total_seconds()/60
            if 10 <= diff <= 16:
                msg = f"EMMAKELLYFX\n🚨 HIGH-IMPACT NEWS\nCurrency: {item.get('country')}\nEvent: {item.get('title')}\nTime: {et.astimezone(WAT).strftime('%I:%M %p')} WAT\nManage risk!"
                chat = int(GROUP) if GROUP else OWNER
                await context.bot.send_message(chat_id=chat, text=msg)
    except: pass

def main():
    app = ApplicationBuilder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("testwelcome", testwelcome))
    app.add_handler(CommandHandler("testnews", testnews))
    app.add_handler(MessageHandler(filters.StatusUpdate.NEW_CHAT_MEMBERS, welcome))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, block_link))
    app.job_queue.run_repeating(check_news, interval=60, first=10)
    print(f"Bot started - Owner: {OWNER}")
    app.run_polling()

if __name__ == "__main__": main()
