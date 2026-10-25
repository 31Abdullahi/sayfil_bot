import os, json, requests, threading, http.server
from datetime import datetime, timezone, timedelta, time
from telegram import Update, ChatPermissions
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, ContextTypes, filters

TOKEN = os.getenv("BOT_TOKEN")
OWNER = int(os.getenv("ADMIN_ID", "0"))
GROUP = os.getenv("GROUP_ID")
WAT = timezone(timedelta(hours=1))

# Fix Render port error - fake web server
def keep_alive():
    port = int(os.getenv("PORT", "10000"))
    try:
        http.server.HTTPServer(("0.0.0.0", port), http.server.BaseHTTPRequestHandler).serve_forever()
    except: pass
threading.Thread(target=keep_alive, daemon=True).start()

def is_owner(uid): return uid == OWNER
def load(f): return json.load(open(f)) if os.path.exists(f) else {}
def save(f,d): json.dump(d, open(f,"w"))
def rules():
    return open("rules.txt").read() if os.path.exists("rules.txt") else "EMMAKELLYFX Rules: No spam, No links, Respect all"
def setups():
    d=load("setups.json"); return d.get("list",[])
def log(a):
    l=load("logs.json")
    if not isinstance(l,list): l=[]
    l.append(f"{datetime.now(WAT).strftime('%m-%d %H:%M')} {a}"); save("logs.json", l[-30:])

# GENERAL - /help /commands /rules /setups
async def help_c(u,c): await u.message.reply_text("Help: /help /commands /rules /setups\nAdmin see /commands for more")
async def commands_c(u,c):
    if is_owner(u.effective_user.id):
        await u.message.reply_text("ADMIN: /announce /pin /warn /warnings /mute /unmute /ban /unban /ruleset /antispam /modlogs /settings /newsreminder /timezone /testwelcome /testnews\nGENERAL: /help /commands /rules /setups")
    else:
        await u.message.reply_text("YOUR COMMANDS: /help /commands /rules /setups")
async def rules_c(u,c): await u.message.reply_text(rules())
async def setups_c(u,c):
    s=setups()
    if not s: await u.message.reply_text("No setups yet"); return
    await u.message.reply_text("SETUPS:\n\n" + "\n\n".join(s[-5:]))

# ADMIN
async def announce_c(u,c):
    if not is_owner(u.effective_user.id): return
    msg=" ".join(c.args) if c.args else (u.message.reply_to_message.text if u.message.reply_to_message else "")
    if not msg: await u.message.reply_text("Use /announce text"); return
    lst=setups(); lst.append(msg); save("setups.json", {"list":lst[-20:]})
    await c.bot.send_message(chat_id=int(GROUP) if GROUP else u.effective_chat.id, text=f"ANNOUNCEMENT:\n\n{msg}"); log("announce")

async def pin_c(u,c):
    if not is_owner(u.effective_user.id): return
    if not u.message.reply_to_message: return
    await c.bot.pin_chat_message(u.effective_chat.id, u.message.reply_to_message.message_id); await u.message.reply_text("Pinned")

async def warn_c(u,c):
    if not is_owner(u.effective_user.id): return
    if not u.message.reply_to_message: return
    w=load("warns.json"); uid=str(u.message.reply_to_message.from_user.id); w[uid]=w.get(uid,0)+1; save("warns.json",w)
    await u.message.reply_text(f"Warned. Total {w[uid]}"); log(f"warn {uid}")

async def warnings_c(u,c):
    if not is_owner(u.effective_user.id): return
    w=load("warns.json"); await u.message.reply_text(str(w) if w else "No warnings")

async def mute_c(u,c):
    if not is_owner(u.effective_user.id): return
    uid=u.message.reply_to_message.from_user.id if u.message.reply_to_message else int(c.args[0]) if c.args else None
    if uid: await c.bot.restrict_chat_member(u.effective_chat.id, uid); await u.message.reply_text(f"Muted {uid}")

async def unmute_c(u,c):
    if not is_owner(u.effective_user.id): return
    uid=u.message.reply_to_message.from_user.id if u.message.reply_to_message else int(c.args[0]) if c.args else None
    if uid:
        p=ChatPermissions(can_send_messages=True, can_send_media_messages=True, can_send_other_messages=True)
        await c.bot.restrict_chat_member(u.effective_chat.id, uid, permissions=p); await u.message.reply_text(f"Unmuted {uid}")

async def ban_c(u,c):
    if not is_owner(u.effective_user.id): return
    uid=u.message.reply_to_message.from_user.id if u.message.reply_to_message else int(c.args[0]) if c.args else None
    if uid: await c.bot.ban_chat_member(u.effective_chat.id, uid); await u.message.reply_text(f"Banned {uid}")

async def unban_c(u,c):
    if not is_owner(u.effective_user.id): return
    if c.args: await c.bot.unban_chat_member(u.effective_chat.id, int(c.args[0])); await u.message.reply_text("Unbanned")

async def ruleset_c(u,c):
    if not is_owner(u.effective_user.id): return
    if not c.args: return
    open("rules.txt","w").write(" ".join(c.args)); await u.message.reply_text("Rules updated")

async def antispam_c(u,c):
    if not is_owner(u.effective_user.id): return
    await u.message.reply_text("Antispam is ALWAYS ON - links auto deleted")

async def settings_c(u,c):
    if not is_owner(u.effective_user.id): return
    await u.message.reply_text(f"Settings - Owner {OWNER} Group {GROUP}")

async def timezone_c(u,c):
    if not is_owner(u.effective_user.id): return
    await u.message.reply_text("Timezone is WAT")

async def modlogs_c(u,c):
    if not is_owner(u.effective_user.id): return
    l=load("logs.json"); await u.message.reply_text("\n".join(l[-10:]) if l else "No logs")

async def newsreminder_c(u,c):
    if not is_owner(u.effective_user.id): return
    await u.message.reply_text("News reminder is ON - 10-15 mins before high impact news")

# TEST COMMANDS YOU ASKED
async def testwelcome_c(u,c):
    if not is_owner(u.effective_user.id): return
    await u.message.reply_text(f"TEST WELCOME\n\nWelcome Test User!\n\n{rules()}")

async def testnews_c(u,c):
    if not is_owner(u.effective_user.id): return
    await u.message.reply_text("TEST NEWS ALERT\nUSD NFP in 12 mins - 2:30 PM WAT - HIGH")

# WELCOME + ANTI-SPAM ALWAYS DELETE
async def welcome(u,c):
    for m in u.message.new_chat_members:
        if m.is_bot: continue
        await c.bot.send_message(chat_id=u.effective_chat.id, text=f"Welcome {m.first_name}!\n\n{rules()}")

async def del_link(u,c):
    if not u.message or not u.message.text: return
    t=u.message.text.lower()
    if "http" in t or "t.me" in t or "www." in t:
        if is_owner(u.effective_user.id): return
        try: await u.message.delete()
        except: pass

async def check_news(c):
    try:
        data=requests.get("https://nfs.faireconomy.media/ff_calendar_thisweek.json",timeout=10).json()
        now=datetime.now(timezone.utc)
        for i in data:
            if i.get("impact")!="High": continue
            try: et=datetime.strptime(f"{i.get('date')} {i.get('time')}","%m-%d-%Y %H:%M:%S").replace(tzinfo=timezone.utc)
            except: continue
            diff=(et-now).total_seconds()/60
            if 10 <= diff <= 16 and GROUP:
                await c.bot.send_message(chat_id=int(GROUP), text=f"NEWS: {i.get('country')} {i.get('title')} in {int(diff)} mins - {et.astimezone(WAT).strftime('%I:%M %p WAT')}")
    except: pass

def main():
    app=ApplicationBuilder().token(TOKEN).build()
    app.add_handler(CommandHandler("help", help_c))
    app.add_handler(CommandHandler("commands", commands_c))
    app.add_handler(CommandHandler("rules", rules_c))
    app.add_handler(CommandHandler("setups", setups_c))
    app.add_handler(CommandHandler("announce", announce_c))
    app.add_handler(CommandHandler("pin", pin_c))
    app.add_handler(CommandHandler("warn", warn_c))
    app.add_handler(CommandHandler("warnings", warnings_c))
    app.add_handler(CommandHandler("mute", mute_c))
    app.add_handler(CommandHandler("unmute", unmute_c))
    app.add_handler(CommandHandler("ban", ban_c))
    app.add_handler
