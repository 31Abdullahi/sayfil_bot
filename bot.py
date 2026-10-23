import logging
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, ContextTypes, filters

TOKEN = "8944546455:AAHU12AyoYjviAwcC3nMnspzvFz5M1e1_Hc"  # <-- paste token here
warns_db = {}
rules_text = "No spam, no porn, no insult. Be respectful."

# --- BASIC ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Sayfil is online ✅\nUse /help to see commands")

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "/ban reply - ban user\n/kick - kick\n/mute - mute\n/unmute - unmute\n"
        "/warn - warn user\n/warns - check warns\n/del - delete msg\n/purge - delete many\n"
        "/pin - pin reply\n/unpin - unpin\n/rules - show rules\n/setrules - set rules\n/admins - list admins\n/welcome on/off - welcome"
    )

# --- MODERATION ---
async def ban(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message.reply_to_message: return
    await context.bot.ban_chat_member(update.effective_chat.id, update.message.reply_to_message.from_user.id)
    await update.message.reply_text("Banned!")

async def kick(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message.reply_to_message: return
    uid = update.message.reply_to_message.from_user.id
    await context.bot.ban_chat_member(update.effective_chat.id, uid)
    await context.bot.unban_chat_member(update.effective_chat.id, uid)
    await update.message.reply_text("Kicked!")

async def mute(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message.reply_to_message: return
    from telegram import ChatPermissions
    await context.bot.restrict_chat_member(update.effective_chat.id, update.message.reply_to_message.from_user.id, ChatPermissions(can_send_messages=False))
    await update.message.reply_text("Muted!")

async def unmute(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message.reply_to_message: return
    from telegram import ChatPermissions
    await context.bot.restrict_chat_member(update.effective_chat.id, update.message.reply_to_message.from_user.id, ChatPermissions(can_send_messages=True, can_send_media_messages=True, can_send_other_messages=True))
    await update.message.reply_text("Unmuted!")

async def warn(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message.reply_to_message: return
    uid = update.message.reply_to_message.from_user.id
    warns_db[uid] = warns_db.get(uid, 0) + 1
    if warns_db[uid] >= 3:
        await context.bot.ban_chat_member(update.effective_chat.id, uid)
        await update.message.reply_text(f"Banned after 3 warns!")
        warns_db[uid] = 0
    else:
        await update.message.reply_text(f"Warn {warns_db[uid]}/3")

async def del_msg(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.reply_to_message:
        await context.bot.delete_message(update.effective_chat.id, update.message.reply_to_message.message_id)
        await context.bot.delete_message(update.effective_chat.id, update.message.message_id)

# --- OTHER ---
async def pin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.reply_to_message:
        await context.bot.pin_chat_message(update.effective_chat.id, update.message.reply_to_message.message_id)

async def rules(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(rules_text)

# welcome & antilink
async def welcome_new(update: Update, context: ContextTypes.DEFAULT_TYPE):
    for m in update.message.new_chat_members:
        await update.message.reply_text(f"Welcome {m.mention_html()}! Read /rules", parse_mode='HTML')

async def antilink(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.text and ("t.me/" in update.message.text or "http" in update.message.text):
        # allow admins
        admins = await context.bot.get_chat_administrators(update.effective_chat.id)
        if update.message.from_user.id in [a.user.id for a in admins]: return
        try:
            await update.message.delete()
            await update.message.reply_text(f"Links not allowed @{update.message.from_user.username}")
        except: pass

app = ApplicationBuilder().token(TOKEN).build()
app.add_handler(CommandHandler("start", start))
app.add_handler(CommandHandler("help", help_cmd))
app.add_handler(CommandHandler("ban", ban))
app.add_handler(CommandHandler("kick", kick))
app.add_handler(CommandHandler("mute", mute))
app.add_handler(CommandHandler("unmute", unmute))
app.add_handler(CommandHandler("warn", warn))
app.add_handler(CommandHandler("del", del_msg))
app.add_handler(CommandHandler("pin", pin))
app.add_handler(CommandHandler("rules", rules))
app.add_handler(MessageHandler(filters.StatusUpdate.NEW_CHAT_MEMBERS, welcome_new))
app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, antilink))

print("Sayfil Bot Running...")
app.run_polling()
