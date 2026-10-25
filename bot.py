import os, json, requests
from datetime import datetime, timezone, timedelta, time
from telegram import Update, ChatPermissions
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, ContextTypes, filters

TOKEN = os.getenv("BOT_TOKEN")
OWNER = int(os.getenv("ADMIN_ID", "0"))
GROUP = os.getenv("GROUP_ID")

WAT = timezone(timedelta(hours=1))
FILES = {"rules": "rules.txt", "setups": "setups.json", "warns": "warns.json", "logs": "modlogs.json", "settings": "settings.json"}

def is_owner(uid): return uid == OWNER
def load_json(f): return json.load(open(f, encoding="utf-8")) if os.path.exists(f) else {}
def save_json(f, d): json.dump(d, open(f, "w", encoding="utf-8"))
def get_rules():
    if os.path.exists(FILES["rules"]): return open(FILES["rules"], encoding="utf-8").read()
    return "📋 EMMAKELLYFX Rules:\n1. Be respectful\n2. No spam/links\n3. No porn/scam\n4. Respect admins"
def get_settings():
    d = load_json(FILES["settings"])
    return {"antispam": d.get("antispam", True), "news": d.get("news", True), "timezone": d.get("timezone", "WAT")}
def log_action(act):
    logs = load_json(FILES["logs"]) if os.path.exists(FILES["logs"]) else []
    if not isinstance(logs, list): logs = []
    logs.append({"time": datetime.now(WAT).strftime("%m-%d %H:%M"), "action": act})
    save_json(FILES["logs"], logs[-50:])

# === B. GENERAL ===
async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("🤖 EMMAKELLYFX BOT HELP\n\n✅ For All Members:\n/help - Show this help\n/commands - List your commands\n/rules - Community rules\n/setups - Recent setups from admin\n\nOwner get extra admin powers.")

async def commands_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if is_owner(update.effective_user.id):
        await update.message.reply_text("🔒 ADMIN COMMANDS (Owner Only):\n/announce <text> or reply\n/pin (reply to message)\n/warn (reply)\n/warnings (reply or list all)\n/mute /unmute (reply)\n/ban /unban <ID or reply>\n/ruleset <new rules>\n/antispam on/off\n/modlogs\n/settings\n/newsreminder on/off\n/timezone WAT/UTC\n\n✅ GENERAL:\n/help, /commands, /rules, /setups")
    else:
        await update.message.reply_text("✅ YOUR COMMANDS:\n/help - Help\n/commands - List commands\n/rules - View rules\n/setups - Recent setups")

async def rules_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await context.bot.send_message(chat_id=update.effective_chat.id, text=get_rules())

async def setups_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    data = load_json(FILES["setups"])
    lst = data.get("list", [])
    if not lst: return await update.message.reply_text("📈 No setups yet. Admin go post soon.")
    await update.message.reply_text("📈 RECENT SETUPS (Last 5):\n\n" + "\n\n---\n\n".join(lst[-5:]))

# === C. ADMIN ===
async def announce_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update.effective_user.id): return await update.message.reply_text("❌ Owner only!")
    msg = " ".join(context.args) if context.args else (update.message.reply_to_message.text if update.message.reply_to_message else "")
    if not msg: return await update.message.reply_text("Usage: /announce Your message OR reply to a message")
    data = load_json(FILES["setups"])
    lst = data.get("list", [])
    lst.append(f"[{datetime.now(WAT).strftime('%m/%d %H:%M WAT')}] {msg}")
    save_json(FILES["setups"], {"list": lst[-20:]})
    target = int(GROUP) if GROUP and GROUP.lstrip("-").isdigit() else update.effective_chat.id
    await context.bot.send_message(chat_id=target, text=f"📢 ANNOUNCEMENT\n\n{msg}")
    log_action(f"Announce: {msg[:40]}")

async def pin_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update.effective_user.id): return await update.message.reply_text("❌ Owner only!")
    if not update.message.reply_to_message: return await update.message.reply_text("Reply to message with /pin")
    try:
        await context.bot.pin_chat_message(update.effective_chat.id, update.message.reply_to_message.message_id)
        await update.message.reply_text("📌 Pinned!"); log_action("Pin message")
    except Exception as e: await update.message.reply_text(f"❌ Pin failed: {e}")

async def warn_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update.effective_user.id): return await update.message.reply_text("❌ Owner only!")
    target = update.message.reply_to_message.from_user if update.message.reply_to_message else None
    if not target: return await update.message.reply_text("Reply to user: /warn")
    warns = load_json(FILES["warns"]); uid=str(target.id); warns[uid]=warns.get(uid,0)+1; save_json(FILES["warns"], warns)
    await update.message.reply_text(f"⚠️ {target.first_name} warned. Total: {warns[uid]}"); log_action(f"Warn {target.first_name} ({warns[uid]})")

async def warnings_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update.effective_user.id): return await update.message.reply_text("❌ Owner only!")
    warns = load_json(FILES["warns"])
    if update.message.reply_to_message:
        uid=str(update.message.reply_to_message.from_user.id); await update.message.reply_text(f"{update.message.reply_to_message.from_user.first_name}: {warns.get(uid,0)} warnings")
    else:
        if not warns: return await update.message.reply_text("No warnings yet")
        txt="\n".join([f"{k}: {v}" for k,v in warns.items()]); await update.message.reply_text(f"⚠️ WARNINGS:\n{txt}")

async def mute_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update.effective_user.id): return await update.message.reply_text("❌ Owner only!")
    uid = update.message.reply_to_message.from_user.id if update.message.reply_to_message else (int(context.args[0]) if context.args and context.args[0].isdigit() else None)
    if not uid: return await update.message.reply_text("Reply or /mute USER_ID")
    try: await context.bot.restrict_chat_member(update.effective_chat.id, uid); await update.message.reply_text(f"🔇 Muted {uid}"); log_action(f"Mute {uid}")
    except Exception as e: await update.message.reply_text(f"Error: {e}")

async def unmute_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update.effective_user.id): return await update.message.reply_text("❌ Owner only!")
    uid = update.message.reply_to_message.from_user.id if update.message.reply_to_message else (int(context.args[0]) if context.args and context.args[0].isdigit() else None)
    if not uid: return await update.message.reply_text("Reply or /unmute USER_ID")
    try: await context.bot.restrict_chat_member(update.effective_chat.id, uid, permissions=ChatPermissions(can_send_messages=True, can_send_media_messages=True, can_send_other_messages=True)); await update.message.reply_text(f"🔊 Unmuted {uid}"); log_action(f"Unmute {uid}")
    except Exception as e: await update.message.reply_text(f"Error: {e}")

async def ban_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update.effective_user.id): return await update.message.reply_text("❌ Owner only!")
    uid = update.message.reply_to_message.from_user.id if update.message.reply_to_message else (int(context.args[0]) if context.args and context.args[0].lstrip("-").isdigit() else None)
    if not uid: return await update.message.reply_text("Reply or /ban USER_ID")
    try: await context.bot.ban_chat_member(update.effective_chat.id, uid); await update.message.reply_text(f"🚫 Banned {uid}"); log_action(f"Ban {uid}")
    except Exception as e: await update.message.reply_text(f"Error: {e}")

async def unban_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update.effective_user.id): return await update.message.reply_text("❌ Owner only!")
    if not context.args: return await update.message.reply_text("Usage: /unban USER_ID")
    try: await context.bot.unban_chat_member(update.effective_chat.id, int(context.args[0])); await update.message.reply_text(f"✅ Unbanned {context.args[0]}"); log_action(f"Unban {context.args[0]}")
    except Exception as e: await update.message.reply_text(f"Error: {e}")

async def ruleset_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update.effective_user.id): return await update.message.reply_text("❌ Owner only!")
    new_rules=" ".join(context.args)
    if not new_rules: return await update.message.reply_text("Usage: /ruleset Your new rules here\nExample: /ruleset No spam, No porn, Respect all")
    open(FILES["rules"],"w",encoding="utf-8").write(new_rules); await update.message.reply_text(f"✅ Rules updated!\n\n{new_rules}"); log_action("Ruleset updated")

async def antispam_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update.effective_user.id): return await update.message.reply_text("❌ Owner only!")
    if not context.args or context.args[0].lower() not in ["on","off"]: return await update.message.reply_text("Usage: /antispam on/off\nBot will ALWAYS auto-delete links for safety")
    s=load_json(FILES["settings"]); s["antispam"]=context.args[0].lower()=="on"; save_json(FILES["settings"], s); await update.message.reply_text(f"✅ Antispam: {context.args[0].upper()} (Links ALWAYS auto-deleted)"); log_action(f"Antispam {context.args[0]}")

async def newsreminder_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update.effective_user.id): return await update.message.reply_text("❌ Owner only!")
    if not context.args or context.args[0].lower() not in ["on","off"]: return await update.message.reply_text("Usage: /newsreminder on/off")
    s=load_json(FILES["settings"]); s["news"]=context.args[0].lower()=="on"; save_json(FILES["settings"], s); await update.message.reply_text(f"✅ News reminder: {context.args[0].upper()}"); log_action(f"News {context.args[0]}")

async def settings_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update.effective_user.id): return await update.message.reply_text("❌ Owner only!")
    s=get_settings(); await update.message.reply_text(f"⚙️ SETTINGS\nAntispam: {s['antispam']} (ALWAYS deletes links)\nNews: {s
