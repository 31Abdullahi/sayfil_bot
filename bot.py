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
def load_json(f):
    if os.path.exists(f):
        try: return json.load(open(f, encoding="utf-8"))
        except: return {}
    return {}
def save_json(f,d): json.dump(d, open(f,"w",encoding="utf-8"))
def get_rules():
    if os.path.exists(FILES["rules"]): return open(FILES["rules"],encoding="utf-8").read()
    return "EMMAKELLYFX Rules:\n1. Be respectful\n2. No spam/links\n3. No porn/scam\n4. Respect admins"
def get_settings():
    d=load_json(FILES["settings"]); return {"antispam":d.get("antispam",True),"news":d.get("news",True),"timezone":d.get("timezone","WAT")}
def log_action(act):
    logs=load_json(FILES["logs"])
    if not isinstance(logs,list): logs=[]
    logs.append({"time":datetime.now(WAT).strftime("%m-%d %H:%M"),"action":act})
    save_json(FILES["logs"],logs[-50:])

async def help_cmd(update, context): await update.message.reply_text("EMMAKELLYFX HELP\n/help\n/commands\n/rules\n/setups\n/testwelcome\n/testnews\nOwner has admin powers.")
async def commands_cmd(update, context):
    if is_owner(update.effective_user.id):
        await update.message.reply_text("ADMIN: /announce /pin /warn /warnings /mute /unmute /ban /unban /ruleset /antispam /modlogs /settings /newsreminder /timezone /testwelcome /testnews\nGENERAL: /help /commands /rules /setups")
    else: await update.message.reply_text("YOURS: /help /commands /rules /setups")
async def rules_cmd(update, context): await context.bot.send_message(chat_id=update.effective_chat.id, text=get_rules())
async def setups_cmd(update, context):
    data=load_json(FILES["setups"]); lst=data.get("list",[])
    if not lst: await update.message.reply_text("No setups yet."); return
    await update.message.reply_text("RECENT SETUPS:\n\n" + "\n\n---\n\n".join(lst[-5:]))
async def announce_cmd(update, context):
    if not is_owner(update.effective_user.id): await update.message.reply_text("Owner only!"); return
    msg=" ".join(context.args) if context.args else (update.message.reply_to_message.text if update.message.reply_to_message else "")
    if not msg: await update.message.reply_text("Usage: /announce text OR reply"); return
    data=load_json(FILES["setups"]); lst=data.get("list",[]); lst.append(f"[{datetime.now(WAT).strftime('%m/%d %H:%M')}] {msg}"); save_json(FILES["setups"],{"list":lst[-20:]})
    target=int(GROUP) if GROUP and GROUP.lstrip("-").isdigit() else update.effective_chat.id
    await context.bot.send_message(chat_id=target, text=f"ANNOUNCEMENT\n\n{msg}"); log_action(f"Announce {msg[:20]}")
async def pin_cmd(update, context):
    if not is_owner(update.effective_user.id): await update.message.reply_text("Owner only!"); return
    if not update.message.reply_to_message: await update.message.reply_text("Reply with /pin"); return
    try: await context.bot.pin_chat_message(update.effective_chat.id, update.message.reply_to_message.message_id); await update.message.reply_text("Pinned!"); log_action("Pin")
    except Exception as e: await update.message.reply_text(f"Pin failed: {e}")
async def warn_cmd(update, context):
    if not is_owner(update.effective_user.id): await update.message.reply_text("Owner only!"); return
    if not update.message.reply_to_message: await update.message.reply_text("Reply: /warn"); return
    t=update.message.reply_to_message.from_user; warns=load_json(FILES["warns"]); uid=str(t.id); warns[uid]=warns.get(uid,0)+1; save_json(FILES["warns"],warns)
    await update.message.reply_text(f"Warned {t.first_name}. Total {warns[uid]}"); log_action(f"Warn {t.first_name}")
async def warnings_cmd(update, context):
    if not is_owner(update.effective_user.id): await update.message.reply_text("Owner only!"); return
    warns=load_json(FILES["warns"])
    if update.message.reply_to_message: uid=str(update.message.reply_to_message.from_user.id); await update.message.reply_text(f"{update.message.reply_to_message.from_user.first_name}: {warns.get(uid,0)} warnings")
    else:
        if not warns: await update.message.reply_text("No warnings"); return
        await update.message.reply_text("WARNINGS:\n" + "\n".join([f"{k}: {v}" for k,v in warns.items()]))
async def mute_cmd(update, context):
    if not is_owner(update.effective_user.id): await update.message.reply_text("Owner only!"); return
    uid=update.message.reply_to_message.from_user.id if update.message.reply_to_message else (int(context.args[0]) if context.args and context.args[0].isdigit() else None)
    if not uid: await update.message.reply_text("Reply or /mute ID"); return
    try: await context.bot.restrict_chat_member(update.effective_chat.id, uid); await update.message.reply_text(f"Muted {uid}"); log_action(f"Mute {uid}")
    except Exception as e: await update.message.reply_text(f"Error {e}")
async def unmute_cmd(update, context):
    if not is_owner(update.effective_user.id): await update.message.reply_text("Owner only!"); return
    uid=update.message.reply_to_message.from_user.id if update.message.reply_to_message else (int(context.args[0]) if context.args and context.args[0].isdigit() else None)
    if not uid: await update.message.reply_text("Reply or /unmute ID"); return
    try: 
        perms=ChatPermissions(can_send_messages=True,can_send_media_messages=True,can_send_other_messages=True)
        await context.bot.restrict_chat_member(update.effective_chat.id, uid, permissions=perms); await update.message.reply_text(f"Unmuted {uid}"); log_action(f"Unmute {uid}")
    except Exception as e: await update.message.reply_text(f"Error {e}")
async def ban_cmd(update, context):
    if not is_owner(update.effective_user.id): await update.message.reply_text("Owner only!"); return
    uid=update.message.reply_to_message.from_user.id if update.message.reply_to_message else (int(context.args[0]) if context.args and context.args[0].lstrip("-").isdigit() else None)
    if not uid: await update.message.reply_text("Reply or /ban ID"); return
    try: await context.bot.ban_chat_member(update.effective_chat.id, uid); await update.message.reply_text(f"Banned {uid}"); log_action(f"Ban {uid}")
    except Exception as e: await update.message.reply_text(f"Error {e}")
async def unban_cmd(update, context):
    if not is_owner(update.effective_user.id): await update.message.reply_text("Owner only!"); return
    if not context.args: await update.message.reply_text("Usage /unban ID"); return
    try: await context.bot.unban_chat_member(update.effective_chat.id, int(context.args[0])); await update.message.reply_text(f"Unbanned {context.args[0]}"); log_action(f"Unban {context.args[0]}")
    except Exception as e: await update.message.reply_text(f"Error {e}")
async def ruleset_cmd(update, context):
    if not is_owner(update.effective_user.id): await update.message.reply_text("Owner only!"); return
    new_rules=" ".join(context.args)
    if not new_rules: await update.message.reply_text("Usage /ruleset new rules"); return
    open(FILES["rules"],"w",encoding="utf-8").write(new_rules); await update.message.reply_text(f"Rules updated:\n\n{new_rules}"); log_action("Ruleset")
async def antispam_cmd(update, context):
    if not is_owner(update.effective_user.id): await update.message.reply_text("Owner only!"); return
    if not context.args or context.args[0].lower() not in ["on","off"]: await update.message.reply_text("Usage /antispam on/off"); return
    s=load_json(FILES["settings"]); s["antispam"]=context.args[0].lower()=="on"; save_json(FILES["settings"],s)
    await update.message.reply_text(f"Antispam: {context.args[0].upper()}"); log_action(f"Antispam {context.args[0]}")
async def newsreminder_cmd(update, context):
    if not is_owner(update.effective_user.id): await update.message.reply_text("Owner only!"); return
    if not context.args or context.args[0].lower() not in ["on","off"]: await update.message.reply_text("Usage /newsreminder on/off"); return
    s=load_json(FILES["settings"]); s["news"]=context.args[0].lower()=="on"; save_json(FILES["settings"],s)
    await update.message.reply_text(f"News: {context.args[0].upper()}"); log_action(f"News {context.args[0]}")
async def settings_cmd(update, context):
    if not is_owner(update.effective_user.id): await update.message.reply_text("Owner only!"); return
    s=get_settings(); await update.message.reply_text(f"SETTINGS\nAntispam {s['antispam']}\nNews {s['news']}\nTimezone {s['timezone']}")
async def timezone_cmd(update, context):
    if not is_owner(update.effective_user.id): await update.message.reply_text("Owner only!"); return
    if not context.args: await update.message.reply_text("Usage /timezone WAT"); return
    s=load_json(FILES["settings"]); s["timezone"]=context.args[0].upper(); save_json(FILES["settings"],s); await update.message.reply_text(f"Timezone {context.args[0].upper()}")
async def modlogs_cmd(update, context):
    if not is_owner(update.effective_user.id): await update.message.reply_text("Owner only!"); return
    logs=load_json(FILES["logs"])
    if not logs or not isinstance(logs,list): await update.message.reply_text("No logs"); return
    await update.message.reply_text("MODLOGS:\n" + "\n".join([f"{l['time']} - {l['action']}" for l in logs[-10:]]))
async def testwelcome_cmd(update, context):
    if not is_owner(update.effective_user.id): await update.message.reply_text("Owner only!"); return
    await context.bot.send_message(chat_id=update.effective_chat.id, text=f"TEST WELCOME:\n\nWelcome Test User to EMMAKELLYFX!\n\n{get_rules()}")
async def testnews_cmd(update, context):
    if not is_owner(update.effective_user.id): await update.message.reply_text("Owner only!"); return
    await context.bot.send_message(chat_id=int(GROUP) if GROUP else update.effective_chat.id, text="TEST NEWS ALERT\n\nUSD - Non-Farm Payrolls\nIn 12 mins - 02:30 PM WAT\nImpact: HIGH - Test only")
async def welcome(update, context):
    for m in update.message.new_chat_members:
        if m.is_bot: continue
        await context.bot.send_message(chat_id=update.effective_chat.id, text=f"Welcome {m.first_name} to EMMAKELLYFX!\n\n{get_rules()}\n\nType /help")
async def block_link(update, context):
    if not update.message or not update.message.text: return
    t=update.message.text.lower()
    if "http" in t or "t.me" in t or "www." in t:
        if is_owner(update.effective_user.id): return
        try: await update.message.delete()
        except: pass
async def check_news(context):
    if not get_settings()["news"]: return
    if not GROUP: return
    try:
        data=requests.get("https://nfs.faireconomy.media/ff_calendar_thisweek.json",timeout=15).json()
        now=datetime.now(timezone.utc)
        for item in data:
            if item.get("impact")!="High": continue
            if item.get("country") not in ["USD","GBP","EUR","JPY","AUD","CAD","CHF","NZD"]: continue
            try: et=datetime.strptime(f"{item.get('date')} {item.get('time')}", "%m-%d-%Y %H:%M:%S").replace(tzinfo=timezone.utc)
            except: continue
            diff=(et-now).total_seconds()/60
            if 10 <= diff <= 16: await context.bot.send_message(chat_id=int(GROUP), text=f"NEWS ALERT\n{item.get('country')} - {item.get('title')}\nIn {int(diff)} mins - {et.astimezone(WAT).strftime('%I:%M %p WAT')}")
    except: pass
async def friday_msg(context): await context.bot.send_message(chat_id=int(GROUP), text="Jummah Mubarak EMMAKELLYFX Family! Blessings!")
async def sunday_msg(context): await context.bot.send_message(chat_id=int(GROUP), text="Happy Sunday EMMAKELLYFX! New week loading!")
async def monday_msg(context): await context.bot.send_message(chat_id=int(GROUP), text="Happy New Week Traders! New profit!")

def main():
    app=ApplicationBuilder().token(TOKEN).build()
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("commands", commands_cmd))
    app.add_handler(CommandHandler("rules", rules_cmd))
    app.add_handler(CommandHandler("setups", setups_cmd))
    app.add_handler(CommandHandler("announce", announce_cmd))
    app.add_handler(CommandHandler("pin", pin_cmd))
    app.add_handler(CommandHandler("warn", warn_cmd))
    app.add_handler(CommandHandler("warnings", warnings_cmd))
    app.add_handler(CommandHandler("mute", mute_cmd))
    app.add_handler(CommandHandler("unmute", unmute_cmd))
    app.add_handler(CommandHandler("ban", ban_cmd))
    app.add_handler(CommandHandler("unban", unban_cmd))
    app.add_handler(CommandHandler("ruleset", ruleset_cmd))
    app.add_handler(CommandHandler("antispam", antispam_cmd))
    app.add_handler(CommandHandler("modlogs", modlogs_cmd))
    app.add_handler(CommandHandler("settings", settings_cmd))
    app.add_handler(CommandHandler("newsreminder", newsreminder_cmd))
    app.add_handler(CommandHandler("timezone", timezone_cmd))
    app.add_handler(CommandHandler("testwelcome", testwelcome_cmd))
    app.add_handler(CommandHandler("testnews", testnews_cmd))
    app.add_handler(MessageHandler(filters.StatusUpdate.NEW_CHAT_MEMBERS, welcome))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, block_link))
    app.job_queue.run_repeating(check_news, interval=60, first=10)
    app.job_queue.run_daily(friday_msg, time=time(7,0), days=(4,))
    app.job_queue.run_daily(sunday_msg, time=time(7,0), days=(6,))
    app.job_queue.run_daily(monday_msg, time=time(5,0), days=(0,))
    print(f"BOT READY Owner {OWNER}")
    app.run_polling()

if __name__=="__main__": main()
