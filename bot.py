import os, json, requests, asyncio, threading
from datetime import datetime, timezone, timedelta, time
from telegram import Update, ChatPermissions
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters
from http.server import HTTPServer, BaseHTTPRequestHandler

try: asyncio.get_event_loop()
except: asyncio.set_event_loop(asyncio.new_event_loop())

TOKEN = os.getenv("BOT_TOKEN")
OWNER = int(os.getenv("ADMIN_ID", "0"))
GROUP = os.getenv("GROUP_ID")
WAT = timezone(timedelta(hours=1))

# Fix for Render FREE Web Service
class H(BaseHTTPRequestHandler):
    def do_GET(self): self.send_response(200); self.end_headers(); self.wfile.write(b"Live")
    def log_message(self,*a): pass
threading.Thread(target=lambda: HTTPServer(("0.0.0.0", int(os.getenv("PORT","10000"))), H).serve_forever(), daemon=True).start()

def is_owner(uid): return uid==OWNER
def load(f): return json.load(open(f)) if os.path.exists(f) else {}
def save(f,d): json.dump(d, open(f,"w"))
def rules(): return open("rules.txt").read() if os.path.exists("rules.txt") else "Rules: No spam, No link, Respect"
def setups(): return load("setups.json").get("list",[])

async def help_c(u,c): await u.message.reply_text("/help /commands /rules /setups /testwelcome /testnews")
async def commands_c(u,c):
    if is_owner(u.effective_user.id): await u.message.reply_text("ADMIN: /announce /pin /warn /warnings /mute /unmute /ban /unban /ruleset /antispam /modlogs /settings /newsreminder /timezone /testwelcome /testnews\nUSER: /help /commands /rules /setups")
    else: await u.message.reply_text("/help /commands /rules /setups")
async def rules_c(u,c): await u.message.reply_text(rules())
async def setups_c(u,c): s=setups(); await u.message.reply_text("No setups" if not s else "\n".join(s[-5:]))
async def announce_c(u,c):
    if not is_owner(u.effective_user.id): return
    m=" ".join(c.args) or (u.message.reply_to_message.text if u.message.reply_to_message else "")
    if m: s=setups(); s.append(m); save("setups.json",{"list":s[-20:]}); await c.bot.send_message(chat_id=int(GROUP) if GROUP else u.effective_chat.id, text=m)
async def pin_c(u,c):
    if is_owner(u.effective_user.id) and u.message.reply_to_message: await c.bot.pin_chat_message(u.effective_chat.id, u.message.reply_to_message.message_id)
async def warn_c(u,c):
    if is_owner(u.effective_user.id) and u.message.reply_to_message:
        w=load("warns.json"); k=str(u.message.reply_to_message.from_user.id); w[k]=w.get(k,0)+1; save("warns.json",w); await u.message.reply_text(f"Warned {w[k]}")
async def warnings_c(u,c): await u.message.reply_text(str(load("warns.json")))
async def mute_c(u,c):
    if is_owner(u.effective_user.id) and u.message.reply_to_message: await c.bot.restrict_chat_member(u.effective_chat.id, u.message.reply_to_message.from_user.id)
async def unmute_c(u,c):
    if is_owner(u.effective_user.id) and u.message.reply_to_message:
        p=ChatPermissions(can_send_messages=True, can_send_media_messages=True, can_send_other_messages=True)
        await c.bot.restrict_chat_member(u.effective_chat.id, u.message.reply_to_message.from_user.id, permissions=p)
async def ban_c(u,c):
    if is_owner(u.effective_user.id) and u.message.reply_to_message: await c.bot.ban_chat_member(u.effective_chat.id, u.message.reply_to_message.from_user.id)
async def unban_c(u,c):
    if is_owner(u.effective_user.id) and c.args: await c.bot.unban_chat_member(u.effective_chat.id, int(c.args[0]))
async def ruleset_c(u,c):
    if is_owner(u.effective_user.id) and c.args: open("rules.txt","w").write(" ".join(c.args)); await u.message.reply_text("Rules updated")
async def antispam_c(u,c): await u.message.reply_text("Antispam ON")
async def settings_c(u,c): await u.message.reply_text("Settings OK")
async def timezone_c(u,c): await u.message.reply_text("WAT")
async def modlogs_c(u,c): await u.message.reply_text("Logs OK")
async def newsreminder_c(u,c): await u.message.reply_text("News ON")
async def testwelcome_c(u,c): await u.message.reply_text(f"TEST WELCOME\n{rules()}")
async def testnews_c(u,c): await u.message.reply_text("TEST NEWS: USD HIGH in 12 mins")
async def welcome(u,c):
    for m in u.message.new_chat_members:
        if m.is_bot: continue
        if m.username:
            tag = f"@{m.username}"
        else:
            tag = f"<a href='tg://user?id={m.id}'>{m.first_name}</a>"
        
        text = f"""Welcome {tag} to our Trading Community! 

📚 Getting Started:

📋 Community Rules:
* Be respectful to all members
* No spam or advertising
* No pornography or NSFW content
* No scams or fake signals
* Use English or Nigerian Pidgin

💡 Trading Etiquette:
* Share knowledge and help others
* Discuss markets responsibly
* Manage your risk

Enjoy your stay! 🎉"""
        await c.bot.send_message(chat_id=u.effective_chat.id, text=text, parse_mode="HTML")
async def dellink(u,c):
    if u.message and u.message.text and ("http" in u.message.text.lower() or "t.me" in u.message.text.lower() or "www." in u.message.text.lower()):
        if not is_owner(u.effective_user.id):
            try: await u.message.delete()
            except: pass

# NEWS FUNCTION - 10-15 mins before HIGH news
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
            if 10 <= diff <= 16:
                await c.bot.send_message(chat_id=int(GROUP), text=f"NEWS ALERT\n{i.get('country')} - {i.get('title')}\nIn {int(diff)} mins - {et.astimezone(WAT).strftime('%I:%M %p WAT')}\nImpact: HIGH")
    except: pass

async def friday_c(c): await c.bot.send_message(chat_id=int(GROUP), text="Jummah Mubarak!")
async def sunday_c(c): await c.bot.send_message(chat_id=int(GROUP), text="Happy Sunday! wishing you profitable weeks ahead")
async def monday_c(c): await c.bot.send_message(chat_id=int(GROUP), text="📈 Happy New Week, Traders! 🚀
Wishing everyone a week full of good setups and great opportunities.
Stay disciplined, patient, and focused on your trading plan.
Manage your risk and let the market come to you. 🎯
Wishing us all a successful and profitable week! 💚")

def main():
    try: requests.get(f"https://api.telegram.org/bot{TOKEN}/deleteWebhook?drop_pending_updates=True",timeout=5)
    except: pass
    app=ApplicationBuilder().token(TOKEN).build()
    for cmd,fn in [("help",help_c),("commands",commands_c),("rules",rules_c),("setups",setups_c),("announce",announce_c),("pin",pin_c),("warn",warn_c),("warnings",warnings_c),("mute",mute_c),("unmute",unmute_c),("ban",ban_c),("unban",unban_c),("ruleset",ruleset_c),("antispam",antispam_c),("settings",settings_c),("timezone",timezone_c),("modlogs",modlogs_c),("newsreminder",newsreminder_c),("testwelcome",testwelcome_c),("testnews",testnews_c)]:
        app.add_handler(CommandHandler(cmd,fn))
    app.add_handler(MessageHandler(filters.StatusUpdate.NEW_CHAT_MEMBERS, welcome))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, dellink))
    app.job_queue.run_repeating(check_news, interval=60, first=10)
    app.job_queue.run_daily(friday_c, time=time(7,0), days=(4,))
    app.job_queue.run_daily(sunday_c, time=time(7,0), days=(6,))
    app.job_queue.run_daily(monday_c, time=time(5,0), days=(0,))
    print("BOT READY"); app.run_polling()

if __name__=="__main__": main()
