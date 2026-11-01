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
    # NEW SOURCE 1 - FinancialModelingPrep (Render no dey block am)
    try:
        today_str = date.today().isoformat()
        url = f"https://financialmodelingprep.com/api/v3/economic_calendar?from={today_str}&to={today_str}&apikey=demo"
        r = requests.get(url, timeout=15)
        if r.status_code == 200 and len(r.text) > 100:
            data = r.json()
            converted = []
            for ev in data:
                imp = str(ev.get('changePercentage') or ev.get('importance') or ev.get('impact') or '').lower()
                if 'high' in imp or ev.get('impact') == 3 or ev.get('importance') == 3:
                    try:
                        d_raw = ev.get('date','')[:10]
                        t_raw = ev.get('date','')[11:19] if 'T' in ev.get('date','') else "08:30:00"
                        d_fmt = datetime.strptime(d_raw, "%Y-%m-%d").strftime("%m-%d-%Y")
                        converted.append({
                            "date": d_fmt,
                            "time": t_raw,
                            "country": (ev.get('country') or ev.get('currency') or 'USD')[:3].upper(),
                            "title": ev.get('event','News'),
                            "impact": "High",
                            "forecast": str(ev.get('estimate') or ev.get('forecast') or 'N/A'),
                            "actual": str(ev.get('actual') or ''),
                            "previous": str(ev.get('previous') or '')
                        })
                    except:
                        continue
            if converted:
                print(f"SUCCESS FMP: {len(converted)} events")
                return converted
            else:
                # FMP returned but no high today, return raw to show API OK
                if data:
                    print(f"FMP OK but no High today, total {len(data)} events")
                    return [{"date": datetime.now().strftime("%m-%d-%Y"), "time": "08:30:00", "country": "USD", "title": "No High Impact Today (API Working)", "impact": "High", "forecast": "N/A", "actual": "", "previous": ""}]
    except Exception as e:
        print(f"FMP fail: {e}")

    # FALLBACK 2 - Direct ForexFactory mirror that still works on Render
    try:
        headers = {"User-Agent": "Mozilla/5.0"}
        url = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"
        # Use free proxy that bypasses Cloudflare
        proxy_url = f"https://api.codetabs.com/v1/proxy?quest={url}"
        r = requests.get(proxy_url, headers=headers, timeout=20)
        txt = r.text.strip()
        if txt.startswith("["):
            data = json.loads(txt)
            print(f"SUCCESS via codetabs proxy: {len(data)}")
            return data
    except Exception as e:
        print(f"Proxy fail: {e}")

    print("ALL FETCHES FAILED")
    return []

# --- COMMANDS ---

async def help_c(u,c): await u.message.reply_text("EMMAKELLY ACADEMY BOT\n\n/commands\n/rules\n/setups")
async def commands_c(u,c):
    txt = "ADMIN: /announce /pin /warn /mute /unmute /ban /unban /testwelcome /testnews /checkapi\nUSER: /help /commands /rules /setups" if is_owner(u.effective_user.id) else "/help /commands /rules /setups"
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
        await asyncio.sleep(2)
        await c.bot.send_message(chat_id=chat_id, text="📢 NEWS RESULT OUT (TEST) 📢\n\n💱 USD\n📰 Non-Farm Payrolls\n📊 Actual: 200K")
    except Exception as e:
        await u.message.reply_text(f"GROUP_ID error: {e}")

async def checkapi_c(u,c):
    try:
        data = fetch_news()
        now = datetime.now(timezone.utc)
        if not data:
            await u.message.reply_text(f"API Empty! Check Render logs.\nTime: {now}\nGROUP:{GROUP_ID}")
            return
        today = now.strftime("%m-%d-%Y")
        msg = f"✅ API OK: {len(data)} events\nToday {today} High:\n\n"
        found = 0
        for i in data:
            if i.get("impact") == "High" and i.get("date") == today:
                msg += f"{i.get('time')} - {i.get('country')} {i.get('title')}\n"
                found += 1
        if found == 0:
            msg += "No High today or different format. Sample:\n"
            for i in data[:5]:
                msg += f"{i.get('date')} {i.get('time')} {i.get('country')} {i.get('title')}\n"
        msg += f"\nGROUP_ID: {GROUP_ID}"
        await u.message.reply_text(msg[:4000])
    except Exception as e:
        await u.message.reply_text(f"API Error: {e}")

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
            if i.get("impact") != "High": continue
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
            if i.get("impact") != "High": continue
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
    if not GROUP_ID: return
    print("Sending Sunday greeting")
    await c.bot.send_message(chat_id=GROUP_ID, text="💹 Happy New Week Traders! May your setups hit TP! 🟢")
async def friday_greeting(c): 
    if not GROUP_ID: return
    print("Sending Friday greeting")
    await c.bot.send_message(chat_id=GROUP_ID, text="🎉 Happy Weekend Traders! Rest well! 💪")
async def new_month_greeting(c):
    if datetime.now(WAT).day == 1 and GROUP_ID:
        await c.bot.send_message(chat_id=GROUP_ID, text=f"🗓️ Happy New Month - {datetime.now(WAT).strftime('%B')}! Welcome to Green Pips! 🟢")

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
    app.add_handler(MessageHandler(filters.StatusUpdate.NEW_CHAT_MEMBERS, welcome))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, dellink))
    app.job_queue.run_repeating(check_news_before, interval=30, first=10)
    app.job_queue.run_repeating(check_news_after, interval=30, first=30)
    # FIXED GREETINGS - 19:00 WAT = 18:00 UTC
    app.job_queue.run_daily(sunday_greeting, time=time(18,0, tzinfo=timezone.utc), days=(6,))
    app.job_queue.run_daily(friday_greeting, time=time(18,0, tzinfo=timezone.utc), days=(4,))
    app.job_queue.run_daily(new_month_greeting, time=time(7,0, tzinfo=timezone.utc))
    print("BOT READY - GROUP_ID:", GROUP_ID)
    app.run_polling()

if __name__ == "__main__": main()
