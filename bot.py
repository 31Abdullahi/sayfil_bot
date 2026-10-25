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

class H(BaseHTTPRequestHandler):
    def do_GET(self): self.send_response(200); self.end_headers(); self.wfile.write(b"Live")
    def log_message(self,*a): pass
threading.Thread(target=lambda: HTTPServer(("0.0.0.0", int(os.getenv("PORT","10000"))), H).serve_forever(), daemon=True).start()

def is_owner(uid): return uid==OWNER
def load(f): return json.load(open(f)) if os.path.exists(f) else {}
def save(f,d): json.dump(d, open(f,"w"))

async def help_c(u,c): await u.message.reply_text("/help /commands /rules /setups /testwelcome /testnews")
async def commands_c(u,c):
    if is_owner(u.effective_user.id): await u.message.reply_text("ADMIN: /announce /pin /warn /mute /ban /ruleset /testwelcome /testnews\nUSER: /help /commands /rules /setups")
    else: await u.message.reply_text("/help /commands /rules /setups")
async def rules_c(u,c): await u.message.reply_text("Rules: No spam, No link, Respect all")
async def setups_c(u,c): s=load("setups.json").get("list",[]); await u.message.reply_text("No setups" if not s else "\n".join(s[-5:]))
async def announce_c(u,c):
    if not is_owner(u.effective_user.id): return
    m=" ".join(c.args) or (u.message.reply_to_message.text if u.message.reply_to_message else "")
    if m: s=load("setups.json").get("list",[]); s.append(m); save("setups.json",{"list":s[-20:]}); await c.bot.send_message(chat_id=int(GROUP) if GROUP else u.effective_chat.id, text=m)
async def pin_c(u,c):
    if is_owner(u.effective_user.id) and u.message.reply_to_message: await c.bot.pin_chat_message(u.effective_chat.id, u.message.reply_to_message.message_id)
async def warn_c(u,c):
    if is_owner(u.effective_user.id) and u.message.reply_to_message:
        w=load("warns.json"); k=str(u.message.reply_to_message.from_user.id); w[k]=w.get(k,0)+1; save("warns.json",w); await u.message.reply_text(f"Warned {w[k]}")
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
async def testwelcome_c(u,c):
    await u.message.reply_text("TEST WELCOME OK")
async def testnews_c(u,c):
    msg = (
        f"🚨 HIGH IMPACT NEWS ALERT 🚨\n\n"
        f"💱 Currency: USD\n"
        f"📰 News: Non-Farm Payrolls (TEST)\n"
        f"⏰ Time: 07:30 PM WAT (in 12 mins)\n"
        f"🔥 Impact: HIGH\n\n"
        f"⚠️ Traders, manage your risk!\n"
        f"Close or reduce your USD trades."
    )
    await c.bot.send_message(chat_id=int(GROUP) if GROUP else u.effective_chat.id, text=msg)
# FIXED WELCOME - NO SYNTAX ERROR + TAG + YOUR TEMPLATE
async def welcome(u,c):
    for m in u.message.new_chat_members:
        if m.is_bot: continue
        if m.username:
            tag = f"@{m.username}"
        else:
            tag = f"<a href='tg://user?id={m.id}'>{m.first_name}</a>"
        msg = (
            f"Welcome {tag} to our Trading Community!\n\n"
            f"Getting Started:\n\n"
            f"Community Rules:\n"
            f"* Be respectful to all members\n"
            f"* No spam or advertising\n"
            f"* No pornography or NSFW content\n"
            f"* No scams or fake signals\n"
            f"* Use English or Nigerian Pidgin\n\n"
            f"Trading Etiquette:\n"
            f"* Share knowledge and help others\n"
            f"* Discuss markets responsibly\n"
            f"* Manage your risk\n\n"
            f"Enjoy your stay!"
        )
        await c.bot.send_message(chat_id=u.effective_chat.id, text=msg, parse_mode="HTML")

async def dellink(u,c):
    if u.message and u.message.text and ("http" in u.message.text.lower() or "t.me" in u.message.text.lower() or "www." in u.message.text.lower()):
        if not is_owner(u.effective_user.id):
            try: await u.message.delete()
            except: pass

async def check_news(c):
    if not GROUP: return
    try:
        data=requests.get("https://nfs.faireconomy.media/ff_calendar_thisweek.json",timeout=10).json()
        now=datetime.now(timezone.utc)
        for i in data:
            if i.get("impact")!="High": continue
            try: 
                et=datetime.strptime(f"{i.get('date')} {i.get('time')}","%m-%d-%Y %H:%M:%S").replace(tzinfo=timezone.utc)
            except: 
                continue
            diff=(et-now).total_seconds()/60
            if 10 <= diff <= 16:
                wat_time = et.astimezone(WAT).strftime('%I:%M %p WAT')
                msg = (
                    f"🚨 HIGH IMPACT NEWS ALERT 🚨\n\n"
                    f"💱 Currency: {i.get('country')}\n"
                    f"📰 News: {i.get('title')}\n"
                    f"⏰ Time: {wat_time} (in {int(diff)} mins)\n"
                    f"🔥 Impact: HIGH\n\n"
                    f"⚠️ Traders, manage your risk!\n"
                    f"Close or reduce your {i.get('country')} trades."
                )
                await c.bot.send_message(chat_id=int(GROUP), text=msg)
    except: pass

def main():
    try: requests.get(f"https://api.telegram.org/bot{TOKEN}/deleteWebhook?drop_pending_updates=True",timeout=5)
    except: pass
    app=ApplicationBuilder().token(TOKEN).build()
    app.add_handler(CommandHandler("help", help_c))
    app.add_handler(CommandHandler("commands", commands_c))
    app.add_handler(CommandHandler("rules", rules_c))
    app.add_handler(CommandHandler("setups", setups_c))
    app.add_handler(CommandHandler("announce", announce_c))
    app.add_handler(CommandHandler("pin", pin_c))
    app.add_handler(CommandHandler("warn", warn_c))
    app.add_handler(CommandHandler("mute", mute_c))
    app.add_handler(CommandHandler("unmute", unmute_c))
    app.add_handler(CommandHandler("ban", ban_c))
    app.add_handler(CommandHandler("unban", unban_c))
    app.add_handler(CommandHandler("ruleset", ruleset_c))
    app.add_handler(CommandHandler("testwelcome", testwelcome_c))
    app.add_handler(CommandHandler("testnews", testnews_c))
    app.add_handler(MessageHandler(filters.StatusUpdate.NEW_CHAT_MEMBERS, welcome))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, dellink))
    app.job_queue.run_repeating(check_news, interval=60, first=10)
    print("BOT READY"); app.run_polling()

if __name__=="__main__": main()
