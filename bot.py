import os, json, requests, asyncio, threading
from datetime import datetime, timezone, timedelta, time
from telegram import Update, ChatPermissions
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters
from http.server import HTTPServer, BaseHTTPRequestHandler

# --- FIX FOR RENDER ---
try: asyncio.get_event_loop()
except: asyncio.set_event_loop(asyncio.new_event_loop())

# --- KEYS ---
TOKEN = os.getenv("BOT_TOKEN")
OWNER = int(os.getenv("ADMIN_ID", "0"))
GROUP = os.getenv("GROUP_ID")
WAT = timezone(timedelta(hours=1))

# --- KEEP ALIVE ---
class H(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.end_headers(); self.wfile.write(b"Bot Live")
    def log_message(self,*a): pass
threading.Thread(target=lambda: HTTPServer(("0.0.0.0", int(os.getenv("PORT","10000"))), H).serve_forever(), daemon=True).start()

def is_owner(uid): return uid == OWNER
def load(f): return json.load(open(f)) if os.path.exists(f) else {}
def save(f,d): json.dump(d, open(f,"w"))

# --- TRACK NEWS TO AVOID SPAM ---
alerted_before = set()
alerted_after = set()

# ===================== COMMANDS =====================
async def help_c(u,c):
    await u.message.reply_text("EMMAKELLY ACADEMY BOT\n\n/commands - see all commands\n/rules - community rules\n/setups - last setups")

async def commands_c(u,c):
    if is_owner(u.effective_user.id):
        text = (
            "ADMIN COMMANDS:\n"
            "/announce your message\n"
            "/pin - reply to pin\n"
            "/warn /mute /unmute /ban /unban - reply to user\n"
            "/testwelcome /testnews\n\n"
            "USER: /help /commands /rules /setups"
        )
    else:
        text = "/help /commands /rules /setups"
    await u.message.reply_text(text)

async def rules_c(u,c):
    await u.message.reply_text(
        "Community Rules:\n"
        "* Be respectful to all members\n"
        "* No spam or advertising\n"
        "* No pornography or NSFW content\n"
        "* No scams or fake signals\n"
        "* Use English or Nigerian Pidgin"
    )

async def setups_c(u,c):
    s = load("setups.json").get("list", [])
    await u.message.reply_text("No setups yet" if not s else "\n".join(s[-5:]))

async def announce_c(u,c):
    if not is_owner(u.effective_user.id): return
    msg = " ".join(c.args) or (u.message.reply_to_message.text if u.message.reply_to_message else "")
    if not msg: return
    s = load("setups.json").get("list", []); s.append(msg); save("setups.json", {"list": s[-20:]})
    await c.bot.send_message(chat_id=int(GROUP) if GROUP else u.effective_chat.id, text=msg)

async def pin_c(u,c):
    if is_owner(u.effective_user.id) and u.message.reply_to_message:
        await c.bot.pin_chat_message(u.effective_chat.id, u.message.reply_to_message.message_id)

async def warn_c(u,c):
    if is_owner(u.effective_user.id) and u.message.reply_to_message:
        w=load("warns.json"); k=str(u.message.reply_to_message.from_user.id); w[k]=w.get(k,0)+1; save("warns.json",w)
        await u.message.reply_text(f"Warned {w[k]}")

async def mute_c(u,c):
    if is_owner(u.effective_user.id) and u.message.reply_to_message:
        await c.bot.restrict_chat_member(u.effective_chat.id, u.message.reply_to_message.from_user.id, ChatPermissions(can_send_messages=False))

async def unmute_c(u,c):
    if is_owner(u.effective_user.id) and u.message.reply_to_message:
        p=ChatPermissions(can_send_messages=True, can_send_media_messages=True, can_send_other_messages=True, can_add_web_page_previews=True)
        await c.bot.restrict_chat_member(u.effective_chat.id, u.message.reply_to_message.from_user.id, permissions=p)

async def ban_c(u,c):
    if is_owner(u.effective_user.id) and u.message.reply_to_message:
        await c.bot.ban_chat_member(u.effective_chat.id, u.message.reply_to_message.from_user.id)

async def unban_c(u,c):
    if is_owner(u.effective_user.id) and c.args:
        await c.bot.unban_chat_member(u.effective_chat.id, int(c.args[0]))

# ===================== WELCOME =====================
async def welcome(u,c):
    for m in u.message.new_chat_members:
        if m.is_bot: continue
        tag = f"@{m.username}" if m.username else f"<a href='tg://user?id={m.id}'>{m.first_name}</a>"
        text = (
            f"Welcome {tag} to our Trading Community!\n\n"
            f"📚 Getting Started:\n\n"
            f"📋 Community Rules:\n"
            f"* Be respectful to all members\n"
            f"* No spam or advertising\n"
            f"* No pornography or NSFW content\n"
            f"* No scams or fake signals\n"
            f"* Use English or Nigerian Pidgin\n\n"
            f"💡 Trading Etiquette:\n"
            f"* Share knowledge and help others\n"
            f"* Discuss markets responsibly\n"
            f"* Manage your risk\n\n"
            f"Enjoy your stay! 🎉"
        )
        await c.bot.send_message(chat_id=u.effective_chat.id, text=text, parse_mode="HTML")

async def testwelcome_c(u,c):
    await u.message.reply_text("Testing welcome - add a new member to see tag")
    await welcome(u,c)

async def testnews_c(u,c):
    before = (
        "🚨 HIGH IMPACT NEWS ALERT 🚨\n\n"
        "💱 Currency: USD\n"
        "📰 News: Non-Farm Payrolls (TEST)\n"
        "⏰ Time: 07:30 PM WAT (in 10 mins)\n"
        "🔥 Impact: HIGH\n"
        "📊 Forecast: 180K | Previous: 175K\n\n"
        "⚠️ Traders, manage your risk!"
    )
    after = (
        "📢 NEWS RESULT OUT 📢\n\n"
        "💱 Currency: USD\n"
        "📰 News: Non-Farm Payrolls\n"
        "📊 Actual: 200K\n"
        "📈 Forecast: 180K | Previous: 175K\n\n"
        "💥 USD STRONG! Volatility expected!"
    )
    try:
        chat_id = int(GROUP) if GROUP else u.effective_chat.id
        await c.bot.send_message(chat_id=chat_id, text=before)
        await asyncio.sleep(2)
        await c.bot.send_message(chat_id=chat_id, text=after)
    except Exception as e:
        await u.message.reply_text(f"{before}\n\n⚠️ GROUP_ID error: {e}")

# ===================== ANTI-LINK =====================
async def dellink(u,c):
    if u.message and u.message.text and ("http" in u.message.text.lower() or "t.me" in u.message.text.lower() or "www." in u.message.text.lower()):
        if not is_owner(u.effective_user.id):
            try: await u.message.delete()
            except: pass

# ===================== NEWS CODE REWRITTEN =====================
# 10 MINS BEFORE + RESULT 2 MINS AFTER

async def check_news_before(c):
    if not GROUP: return
    try:
        data = requests.get("https://nfs.faireconomy.media/ff_calendar_thisweek.json", timeout=10).json()
        now = datetime.now(timezone.utc)
        for i in data:
            if i.get("impact") != "High": continue
            try: et = datetime.strptime(f"{i.get('date')} {i.get('time')}","%m-%d-%Y %H:%M:%S").replace(tzinfo=timezone.utc)
            except: continue
            diff = (et-now).total_seconds()/60
            key = f"{i.get('date')}{i.get('time')}{i.get('title')}"
            # 10 MINS WINDOW: 8-12 mins
            if 8 <= diff <= 12 and key not in alerted_before:
                alerted_before.add(key)
                wt = et.astimezone(WAT).strftime('%I:%M %p WAT')
                forecast = i.get('forecast') or 'N/A'
                previous = i.get('previous') or 'N/A'
                msg = (
                    f"🚨 HIGH IMPACT NEWS ALERT 🚨\n\n"
                    f"💱 Currency: {i.get('country')}\n"
                    f"📰 News: {i.get('title')}\n"
                    f"⏰ Time: {wt} (in {int(diff)} mins)\n"
                    f"🔥 Impact: HIGH\n"
                    f"📊 Forecast: {forecast} | Previous: {previous}\n\n"
                    f"⚠️ Traders, manage your risk!\n"
                    f"Close or reduce your {i.get('country')} trades."
                )
                await c.bot.send_message(chat_id=int(GROUP), text=msg)
    except Exception as e:
        print(f"Before error: {e}")

async def check_news_after(c):
    if not GROUP: return
    try:
        data = requests.get("https://nfs.faireconomy.media/ff_calendar_thisweek.json", timeout=10).json()
        now = datetime.now(timezone.utc)
        for i in data:
            if i.get("impact") != "High": continue
            if not i.get("actual"): continue
            try: et = datetime.strptime(f"{i.get('date')} {i.get('time')}","%m-%d-%Y %H:%M:%S").replace(tzinfo=timezone.utc)
            except: continue
            diff = (now-et).total_seconds()/60
            key = f"{i.get('date')}{i.get('time')}{i.get('title')}_after"
            # 2 MINS AFTER WINDOW: 1-5 mins
            if 1 <= diff <= 5 and key not in alerted_after:
                alerted_after.add(key)
                actual = i.get('actual') or 'N/A'
                forecast = i.get('forecast') or 'N/A'
                previous = i.get('previous') or 'N/A'
                msg = (
                    f"📢 NEWS RESULT OUT 📢\n\n"
                    f"💱 Currency: {i.get('country')}\n"
                    f"📰 News: {i.get('title')}\n"
                    f"📊 Actual: {actual}\n"
                    f"📈 Forecast: {forecast} | Previous: {previous}\n\n"
                    f"💥 {i.get('country')} volatility! Manage risk!"
                )
                await c.bot.send_message(chat_id=int(GROUP), text=msg)
    except Exception as e:
        print(f"After error: {e}")

async def sunday_greeting(c):
    msg = (
        "💹 Happy New Week Traders! 💹\n\n"
        "Wishing you profitability this week! 📈\n"
        "May all your setups hit TP this week! 🟢\n\n"
        "EMMAKELLYFX ACADEMY"
    )
    await c.bot.send_message(chat_id=int(GROUP), text=msg)

async def friday_greeting(c):
    msg = (
        "🎉 Happy Weekend Traders! 🎉\n\n"
        "Wishing you profitability! Well done for the week!\n"
        "Rest, review your trades and prepare for next week! 💪\n\n"
        "EMMAKELLYFX ACADEMY"
    )
    await c.bot.send_message(chat_id=int(GROUP), text=msg)

async def new_month_greeting(c):
    if datetime.now(WAT).day != 1: return
    month_name = datetime.now(WAT).strftime('%B')
    msg = (
        f"🗓️ Happy New Month - {month_name}! 🗓️\n\n"
        f"Wishing you profitability this month! 📈💰\n"
        f"New month, new profits, new testimonies!\n\n"
        f"Welcome to your month of Green Pips! 🟢\n\n"
        f"EMMAKELLYFX ACADEMY"
    )
    await c.bot.send_message(chat_id=int(GROUP), text=msg)

# ===================== START =====================
def main():
    try: requests.get(f"https://api.telegram.org/bot{TOKEN}/deleteWebhook?drop_pending_updates=True", timeout=5)
    except: pass
    app = ApplicationBuilder().token(TOKEN).build()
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
    app.add_handler(CommandHandler("testwelcome", testwelcome_c))
    app.add_handler(CommandHandler("testnews", testnews_c))
    app.add_handler(MessageHandler(filters.StatusUpdate.NEW_CHAT_MEMBERS, welcome))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, dellink))
    
    app.job_queue.run_repeating(check_news_before, interval=60, first=10)
    app.job_queue.run_repeating(check_news_after, interval=60, first=30)
    app.job_queue.run_daily(sunday_greeting, time=time(19,0), days=(6,))
    app.job_queue.run_daily(friday_greeting, time=time(19,0), days=(4,))
    app.job_queue.run_daily(new_month_greeting, time=time(7,0))
    
    print("BOT READY")
    app.run_polling()

if __name__ == "__main__": main()
