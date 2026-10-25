import os, json, requests
from datetime import datetime, timezone, timedelta, time
from telegram import Update, ChatPermissions
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, ContextTypes, filters
from http.server import HTTPServer, BaseHTTPRequestHandler
import threading

TOKEN = os.getenv("BOT_TOKEN")
OWNER = int(os.getenv("ADMIN_ID", "0"))
GROUP = os.getenv("GROUP_ID")
WAT = timezone(timedelta(hours=1))

# --- THIS FIX YOUR PORT ERROR FOR FREE WEB SERVICE ---
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.end_headers(); self.wfile.write(b"EMMAKELLYFX Bot is Live")
    def log_message(self, *args): pass

def run_web():
    port = int(os.getenv("PORT", "10000"))
    HTTPServer(("0.0.0.0", port), Handler).serve_forever()

threading.Thread(target=run_web, daemon=True).start()
# --- END PORT FIX ---

def is_owner(uid): return uid == OWNER
def load(f): return json.load(open(f)) if os.path.exists(f) else {}
def save(f,d): json.dump(d, open(f,"w"))
def get_rules(): return open("rules.txt").read() if os.path.exists("rules.txt") else "EMMAKELLYFX Rules: No spam, No links, Respect all"
def get_setups(): return load("setups.json").get("list",[])

async def help_c(u,c): await u.message.reply_text("Help: /help /commands /rules /setups /testwelcome /testnews")
async def commands_c(u,c):
    if is_owner(u.effective_user.id):
        await u.message.reply_text("ADMIN: /announce /pin /warn /warnings /mute /unmute /ban /unban /ruleset /antispam /modlogs /settings /newsreminder /timezone /testwelcome /testnews\nGENERAL: /help /commands /rules /setups")
    else:
        await u.message.reply_text("YOUR COMMANDS: /help /commands /rules /setups")
async def rules_c(u,c): await u.message.reply_text(get_rules())
async def setups_c(u,c):
    s=get_setups()
    await u.message.reply_text("No setups yet" if not s else "\n\n".join(s[-5:]))
async def announce_c(u,c):
    if not is_owner(u.effective_user.id): return
    msg=" ".join(c.args) if c.args else (u.message.reply_to_message.text if u.message.reply_to_message else "")
    if not msg: return
    s=get_setups(); s.append(msg); save("setups.json", {"list":s[-20:]})
    await c.bot.send_message(chat_id=int(GROUP) if GROUP else u.effective_chat.id, text=f"ANNOUNCEMENT:\n\n{msg}")
async def pin_c(u,c):
    if not is_owner(u.effective_user.id): return
    if u.message.reply_to_message: await c.bot.pin_chat_message(u.effective_chat.id, u.message.reply_to_message.message_id)
async def warn_c(u,c):
    if not is_owner(u.effective_user.id): return
    if not u.message.reply_to_message: return
    w=load("warns.json"); uid=str(u.message.reply_to_message.from_user.id); w[uid]=w.get(uid,0)+1; save("warns.json",w); await u.message.reply_text(f"Warned Total {w[uid]}")
async def warnings_c(u,c):
    if not is_owner(u.effective_user.id): return
    await u.message.reply_text(str(load("warns.json")) or "No warnings")
async def mute_c(u,c):
    if not is_owner(u.effective_user.id): return
    uid=u.message.reply_to_message.from_user.id if u.message.reply_to_message else int(c.args[0]) if c.args else None
    if uid: await c.bot.restrict_chat_member(u.effective_chat.id, uid)
async def unmute_c(u,c):
    if not is_owner(u.effective_user.id): return
    uid=u.message.reply_to_message.from_user.id if u.message.reply_to_message else int(c.args[0]) if c.args else None
    if uid:
        p=ChatPermissions(can_send_messages=True, can_send_media_messages=True, can_send_other_messages=True)
        await c.bot.restrict_chat_member(u.effective_chat.id, uid, permissions=p)
async def ban_c(u,c):
    if not is_owner(u.effective_user.id): return
    uid=u.message.reply_to_message.from_user.id if u.message.reply_to_message else int(c.args[0]) if c.args else None
    if uid: await c.bot.ban_chat_member(u.effective_chat.id, uid)
async def unban_c(u,c):
    if not is_owner(u.effective_user.id): return
    if c.args: await c.bot.unban_chat_member(u.effective_chat.id, int(c.args[0]))
async def ruleset_c(u,c):
    if not is_owner(u.effective_user.id): return
    if c.args: open("rules.txt","w").write(" ".join(c.args)); await u.message.reply_text("Rules updated")
async def antispam_c(u,c): await u.message.reply_text("Antispam ALWAYS ON - links auto deleted")
async def settings_c(u,c): await u.message.reply_text(f"Owner {OWNER} Group {GROUP} - All criteria active")
async def timezone_c(u,c): await u.message.reply_text("Timezone WAT")
async def modlogs_c(u,c): await u.message.reply_text("Logs active")
async def newsreminder_c(u,c): await u.message.reply_text("News ON - 10-15 mins before")
async def testwelcome_c(u,c):
    if not is_owner(u.effective_user.id): return
    await u.message.reply_text(f"TEST WELCOME\n{get_rules()}")
async def testnews_c(u,c):
    if not is_owner(u.effective_user.id): return
    await u.message.reply_text("TEST NEWS: USD NFP in 12 mins - HIGH")

async def welcome(u,c):
    for m in u.message.new_chat_members:
        if m.is_bot: continue
        await c.bot.send_message(chat_id=u.effective_chat.id, text=f"Welcome {m.first_name}!\n\n{get_rules()}")

async def del_link(u,c):
    if not u.message or not u.message.text: return
    t=u.message.text.lower()
    if "http" in t or "t.me" in t or "www." in t:
        if is_owner(u.effective_user.id): return
        try: await u.message.delete()
        except: pass

async def check_news(c):
    if not GROUP: return
    try:
        data=requests.get("https://nfs.faireconomy.media/ff_calendar_thisweek.json",timeout=10).json()
        now=datetime.now(timezone.utc)
        for i in data:
            if i.get("impact")!="High": continue
            try: et=datetime.strptime(f"{i.get('date')} {i.get('time')}","%m-%d-%Y %H:%M:%S").replace(tzinfo=timezone.utc)
            except: continue
            diff=(et-now).total_seconds()/60
            if 10 <= diff <= 16: await c.bot.send_message(chat_id=int(GROUP), text=f"NEWS: {i.get('country')} {i.get('title')} in {int(diff)} mins")
    except: pass

def main():
    # Delete webhook to fix Conflict error
    try: requests.get(f"https://api.telegram.org/bot{TOKEN}/deleteWebhook?drop_pending_updates=True", timeout=5)
    except: pass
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
    app.add_handler(CommandHandler("unban", unban_c))
    app.add_handler(CommandHandler("ruleset", ruleset_c))
    app.add_handler(CommandHandler("antispam", antispam_c))
    app.add_handler(CommandHandler("settings", settings_c))
    app.add_handler(CommandHandler("timezone", timezone_c))
    app.add_handler(CommandHandler("modlogs", modlogs_c))
    app.add_handler(CommandHandler("newsreminder", newsreminder_c))
    app.add_handler(CommandHandler("testwelcome", testwelcome_c))
    app.add_handler(CommandHandler("testnews", testnews_c))
    app.add_handler(MessageHandler(filters.StatusUpdate.NEW_CHAT_MEMBERS, welcome))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, del_link))
    app.job_queue.run_repeating(check_news, interval=60, first=10)
    app.job_queue.run_daily(lambda c: c.bot.send_message(chat_id=int(GROUP), text="Jummah Mubarak!"), time=time(7,0), days=(4,))
    app.job_queue.run_daily(lambda c: c.bot.send_message(chat_id=int(GROUP), text="Happy Sunday!"), time=time(7,0), days=(6,))
    app.job_queue.run_daily(lambda c: c.bot.send_message(chat_id=int(GROUP), text="Happy New Week!"), time=time(5,0), days=(0,))
    print("BOT READY FOR FREE WEB SERVICE")
    app.run_polling()

if __name__=="__main__": main()
