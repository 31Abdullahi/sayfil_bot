from flask import Flask
import threading
import os
import logging
from telegram import Update, ChatPermissions
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, ContextTypes, filters

app_web = Flask(__name__)
@app_web.route('/')
def home():
    return "EMMAKELLYFX Bot is Alive!"

def run_web():
    app_web.run(host='0.0.0.0', port=10000)

threading.Thread(target=run_web, daemon=True).start()

BOT_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))

logging.basicConfig(level=logging.INFO)

WAT_BULLY = ["fuck", "mumu", "ode", "idiot", "stupid"]

async def welcome(update: Update, context: ContextTypes.DEFAULT_TYPE):
    for m in update.message.new_chat_members:
        await update.message.reply_text(f'Welcome "{m.first_name}" to EMMAKELLYFX Trading Community! Be respectful, No spam, No porn, No scam. Enjoy!')

async def check(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.message.text:
        return
    text = update.message.text.lower()
    chat_id = update.effective_chat.id
    uid = update.effective_user.id
    if "http://" in text or "https://" in text or "t.me/" in text:
        admins = await context.bot.get_chat_administrators(chat_id)
        admin_ids = [a.user.id for a in admins]
        if uid not in admin_ids:
            await update.message.delete()
            await context.bot.send_message(chat_id, f"Links not allowed for {update.effective_user.first_name}")

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Bot Active /ban /mute /pin")

async def ban(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.reply_to_message:
        await context.bot.ban_chat_member(update.effective_chat.id, update.message.reply_to_message.from_user.id)
        await update.message.reply_text("Banned")

def main():
    app = ApplicationBuilder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("ban", ban))
    app.add_handler(MessageHandler(filters.StatusUpdate.NEW_CHAT_MEMBERS, welcome))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, check))
    print("Bot starting...")
    app.run_polling()

if __name__ == "__main__":
    main()
