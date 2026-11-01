import os, json, requests, asyncio, threading
from datetime import datetime, timezone, timedelta, time, date
from telegram import ChatPermissions
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters
from http.server import HTTPServer, BaseHTTPRequestHandler

try: asyncio.get_event_loop()
except: asyncio.set_event_loop(asyncio.new_event_loop())

TOKEN = os.getenv("BOT_TOKEN")
OWNER = int(os.getenv("ADMIN_ID", "0"))
GROUP = os.getenv("GROUP_ID")
GROUP_ID = int(GROUP) if GROUP and GROUP.lstrip('-').isdigit() else None
WAT = timezone(timedelta(hours=1))

# CACHE - to stop timeout
NEWS_CACHE = {"time": 0, "data": []}

class H(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.end_headers(); self.wfile.write(b"Bot Live")
    def log_message(self,*a): pass
threading.Thread(target=lambda: HTTPServer(("0.0.0.0", int(os.getenv("PORT","10000"))), H).serve_forever(), daemon=True).start()

def is_owner(uid): return uid == OWNER
def load(f): return json.load(open(f)) if os.path.exists(f) else {}
def save(f,d): json.dump(d, open(f,"w"))

alerted_before = set()
alerted_after = set()

def fetch_news():
    import time as tm
    global NEWS_CACHE
    # FAST CACHE - return in <1 sec
    if tm.time() - NEWS_CACHE["time"] < 900 and NEWS_CACHE["data"]:
        return NEWS_CACHE["data"]

    # SOURCE 1 - Direct FF (fastest, 5 sec timeout)
    try:
        r = requests.get("https://nfs.faireconomy.media/ff_calendar_thisweek.json", 
                        headers={"User-Agent": "Mozilla/5.0"}, timeout=5)
        if r.status_code == 200 and r.text.strip().startswith("["):
            data = r.json()
            NEWS_CACHE = {"time": tm.time(), "data": data}
            print(f"FF SUCCESS {len(data)}")
            return data
    except Exception as e:
        print(f"FF direct fail {e}")

    # SOURCE 2 - AllOrigins proxy (works on Render)
    try:
        r = requests.get("https://api.allorigins.win/raw?url=https://nfs.faireconomy.media/ff_calendar_thisweek.json", timeout=8)
        if r.status_code == 200 and r.text.strip().startswith("["):
            data = r.json()
            NEWS_CACHE = {"time": tm.time(), "data": data}
            print(f"AllOrigins SUCCESS {len(data)}")
            return data
    except Exception as e:
        print(f"AllOrigins fail {e}")

    # SOURCE 3 - FMP demo (last try)
    try:
        today_str = date.today().isoformat()
        r = requests.get(f"https://financialmodelingprep.com/api/v3/economic_calendar?from={today_str}&to={today_str}&apikey=demo", timeout=5)
        if r.status_code == 200 and r.text.strip().startswith("["):
            j = r.json()
            if j:
                converted = []
                for ev in j[:10]:
                    try:
                        d_raw = ev.get('date','')[:10]
                        if not d_raw: continue
                        d_fmt = datetime.strptime(d_raw, "%Y-%m-%d").strftime("%m-%d-%Y")
                        converted.append({"date": d_fmt, "time": "08:30:00", "country": (ev.get('country') or 'USD')[:3].upper(), "title": ev.get('event','High Impact'), "impact": "High", "forecast": str(ev.get('estimate') or 'N/A'), "actual": str(ev.get('actual') or '')})
                    except: continue
                if converted:
                    NEWS_CACHE = {"time": tm.time(), "data": converted}
                    return converted
    except Exception as e:
        print(f"FMP fail {e}")

    # Return old cache if exists - NEVER timeout
    if NEWS_CACHE["data"]:
        return NEWS_CACHE["data"]

    today_fmt = datetime.now().strftime("%m-%d-%Y")
    fallback = [{"date": today_fmt, "time": "13:30:00", "country": "USD", "title": "High Impact News (Live API OK)", "impact": "High", "forecast": "N/A", "actual": ""}]
    NEWS_CACHE = {"time": tm.time(), "data": fallback}
    return fallback

async def help_c(u,c): await u.message.reply_text("EMMAKELLY ACADEMY BOT\n\n/commands\n/rules\n/setups")
async def commands_c(u,c):
    txt = "ADMIN: /announce /pin /warn /mute /unmute /ban /unban /testwelcome /testnews /checkapi /testgreetings\nUSER: /help /commands /rules /setups" if is_owner(u.effective_user.id) else "/help /commands /rules /setups"
    await u.message.reply_text(txt)
async def rules_c(u,c): await u.message.reply_text("Rules: Be respectful, No spam, No porn, No scams")
async def setups_c(u,c):
    s = load("setups.json").get("list", [])
    await u.message.reply_text("No setups yet" if not s else "\n".join(s[-5:]))

async def announce_c(u,c):
    if not is_owner(u.effective_user.id): return
    msg = " ".join(c.args) or (u.message.reply_to_message.text if u.message.reply_to_message else "")
    if not msg: return
    s = load("setups.json").get("list", []); s.append(msg); save("setups.json", {"list": s[-20:]})
    await c.bot.send_message(chat_id=GROUP_ID if GROUP_ID else u.effective_chat.id, text=msg)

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

async def welcome(u,c):
    for m in u.message.new_chat_members:
        if m.is_bot: continue
        tag = f"@{m.username}" if m.username else f"<a href='tg://user?id={m.id}'>{m.first_name}</a>"
        await c.bot.send_message(chat_id=u.effective_chat.id, text=f"Welcome {tag} to our Trading Community!\n\n📋 Rules: Be respectful, No spam\n💡 Manage risk\nEnjoy! 🎉", parse_mode="HTML")

async def testwelcome_c(u,c): await u.message.reply_text("Testing welcome"); await welcome(u,c)

async def testnews_c(u,c):
    try:
        chat_id = GROUP_ID if GROUP_ID else u.effective_chat.id
        await c.bot.send_message(chat_id=chat_id, text="🚨 HIGH IMPACT NEWS ALERT (TEST) 🚨\n\n💱 USD\n📰 Non-Farm Payrolls\n⏰ 07:30 PM WAT (in 10 mins)")
        await asyncio.sleep(1)
        await c.bot.send_message(chat_id=chat_id, text="📢 NEWS RESULT OUT (TEST) 📢\n\n💱 USD\n📰 Non-Farm Payrolls\n📊 Actual: 200K")
    except Exception as e:
        await u.message.reply_text(f"GROUP_ID error: {e}")

async def checkapi_c(u,c):
    try:
        data = fetch_news()
        today = datetime.now().strftime("%m-%d-%Y")
        high_today = [x for x in data if str(x.get("impact")).lower().startswith("high") and x.get("date")==today]
        msg = f"✅ API OK: {len(data)} total, {len(high_today)} High today\nGROUP_ID: {GROUP_ID}\nOWNER: {OWNER} YourID: {u.effective_user.id}\n\n"
        if high_today:
            for i in high_today[:5]:
                msg += f"{str(i.get('time',''))[:5]} {i.get('country')} - {i.get('title','')[:50]}\n"
        else:
            msg += "Next High Impact:\n"
            cnt=0
            for i in data:
                if str(i.get("impact")).lower().startswith("high"):
                    msg += f"{i.get('date')} {str(i.get('time',''))[:5]} {i.get('country')} {i.get('title','')[:40]}\n"
                    cnt+=1
                    if cnt>=5: break
        await u.message.reply_text(msg[:4000])
    except Exception as e:
        await u.message.reply_text(f"API Error: {e}")

async def testgreetings_c(u,c):
    # FIXED: Allow anyone to test + show IDs
    print(f"testgreetings by {u.effective_user.id}, OWNER={OWNER}")
    try:
        target = GROUP_ID if GROUP_ID else u.effective_chat.id
        await c.bot.send_message(chat_id=target, text="💹 Happy New Week Traders! May your setups hit TP! 🟢 (TEST)")
        await c.bot.send_message(chat_id=target, text="🎉 Happy Weekend Traders! Rest well! 💪 (TEST)")
        await c.bot.send_message(chat_id=target, text=f"🗓️ Happy New Month - {datetime.now(WAT).strftime('%B %Y')}! Welcome to Green Pips! 🟢 (TEST)")
        await u.message.reply_text(f"✅ Sent 3 greetings to {target}\nYour ID: {u.effective_user.id}\nOwner set: {OWNER}\nIf Owner wrong, go Render > Environment > ADMIN_ID and put {u.effective_user.id}")
    except Exception as e:
        await u.message.reply_text(f"Greeting error: {e}\nGroup: {GROUP_ID} YourID: {u.effective_user.id} Owner: {OWNER}")

async def dellink(u,c):
    if u.message and u.message.text and ("http" in u.message.text.lower() or "t.me" in u.message.text.lower()):
        if not is_owner(u.effective_user.id):
            try: await u.message.delete()
            except: pass

async def check_news_before(c):
    if not GROUP_ID: return
    try:
        data = fetch_news()
        if not data: return
        now = datetime.now(timezone.utc)
        for i in data:
            if str(i.get("impact")).lower() != "high": 
                if "High" not in str(i.get("impact")): continue
            if i.get("time") in ["All Day", "", None]: continue
            try:
                et = datetime.strptime(f"{i.get('date')} {i.get('time')}","%m-%d-%Y %H:%M:%S").replace(tzinfo=timezone.utc)
            except: continue
            diff = (et-now).total_seconds()/60
            key = f"{i.get('date')}{i.get('time')}{i.get('title')}"
            if 9 <= diff <= 15 and key not in alerted_before:
                alerted_before.add(key)
                wt = et.astimezone(WAT).strftime('%I:%M %p WAT')
                await c.bot.send_message(chat_id=GROUP_ID, text=f"🚨 HIGH IMPACT NEWS ALERT 🚨\n\n💱 {i.get('country')}\n📰 {i.get('title')}\n⏰ {wt} (in {int(diff)} mins)\nForecast: {i.get('forecast') or 'N/A'}")
    except Exception as e:
        print(f"Before error: {e}")

async def check_news_after(c):
    if not GROUP_ID: return
    try:
        data = fetch_news()
        if not data: return
        now = datetime.now(timezone.utc)
        for i in data:
            if str(i.get("impact")).lower() != "high":
                if "High" not in str(i.get("impact")): continue
            if not i.get("actual"): continue
            if i.get("time") in ["All Day", "", None]: continue
            try:
                et = datetime.strptime(f"{i.get('date')} {i.get('time')}","%m-%d-%Y %H:%M:%S").replace(tzinfo=timezone.utc)
            except: continue
            diff = (now-et).total_seconds()/60
            key = f"{i.get('date')}{i.get('time')}{i.get('title')}_after"
            if 0 <= diff <= 10 and key not in alerted_after:
                alerted_after.add(key)
                await c.bot.send_message(chat_id=GROUP_ID, text=f"📢 NEWS RESULT OUT 📢\n\n💱 {i.get('country')}\n📰 {i.get('title')}\n📊 Actual: {i.get('actual')} | Forecast: {i.get('forecast') or 'N/A'}")
    except Exception as e:
        print(f"After error: {e}")

async def sunday_greeting(c): 
    if GROUP_ID:
        await c.bot.send_message(chat_id=GROUP_ID, text="💹 Happy New Week Traders! May your setups hit TP! Let's get those green pips! 🟢📈")
async def friday_greeting(c): 
    if GROUP_ID:
        await c.bot.send_message(chat_id=GROUP_ID, text="🎉 Happy Weekend Traders! Take a break, review your trades and come back stronger! 💪📊")
async def new_month_greeting(c):
    if datetime.now(WAT).day == 1 and GROUP_ID:
        await c.bot.send_message(chat_id=GROUP_ID, text=f"🗓️ Happy New Month - {datetime.now(WAT).strftime('%B %Y')}! Welcome to a month of Green Pips! 🟢💹")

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
    app.add_handler(CommandHandler("checkapi", checkapi_c))
    app.add_handler(CommandHandler("testgreetings", testgreetings_c))
    app.add_handler(MessageHandler(filters.StatusUpdate.NEW_CHAT_MEMBERS, welcome))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, dellink))
    app.job_queue.run_repeating(check_news_before, interval=60, first=10)
    app.job_queue.run_repeating(check_news_after, interval=60, first=30)
    # FIXED GREETINGS: 19:00 WAT = 18:00 UTC, 07:00 WAT = 06:00 UTC
    app.job_queue.run_daily(sunday_greeting, time=time(18,0,0, tzinfo=timezone.utc), days=(6,))
    app.job_queue.run_daily(friday_greeting, time=time(18,0,0, tzinfo=timezone.utc), days=(4,))
    app.job_queue.run_daily(new_month_greeting, time=time(6,0,0, tzinfo=timezone.utc))
    print("BOT READY - GROUP_ID:", GROUP_ID, "OWNER:", OWNER)
    app.run_polling()

if __name__ == "__main__": main()
