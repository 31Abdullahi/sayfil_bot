import os, json, requests, asyncio, threading
from datetime import datetime, timezone, timedelta, time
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
NEWS_CACHE = {"time": 0, "data": []}

class H(BaseHTTPRequestHandler):
    def do_GET(self): self.send_response(200); self.end_headers(); self.wfile.write(b"Bot Live")
    def log_message(self,*a): pass
threading.Thread(target=lambda: HTTPServer(("0.0.0.0", int(os.getenv("PORT","10000"))), H).serve_forever(), daemon=True).start()

def is_owner(uid): return uid == OWNER
def load(f): return json.load(open(f)) if os.path.exists(f) else {}
def save(f,d): json.dump(d, open(f,"w"))

# === MULTI GROUP ===
def get_all_groups():
    d = load("groups.json"); groups = d.get("ids", [])
    if GROUP_ID and GROUP_ID not in groups:
        groups.append(GROUP_ID); save("groups.json", {"ids": groups})
    return groups
def add_group(chat_id):
    if chat_id > 0: return
    d = load("groups.json"); ids = d.get("ids", [])
    if chat_id not in ids:
        ids.append(chat_id); save("groups.json", {"ids": ids})

alerted_before = set(); alerted_after = set()

# === ADMIN CHECK - OWNER + GROUP ADMINS ===
async def is_admin(u,c):
    if is_owner(u.effective_user.id): return True
    try:
        m = await c.bot.get_chat_member(u.effective_chat.id, u.effective_user.id)
        return m.status in ["administrator","creator"]
    except: return False
async def is_group_admin_id(user_id, chat_id, bot):
    if user_id == OWNER: return True
    try:
        m = await bot.get_chat_member(chat_id, user_id)
        return m.status in ["administrator","creator"]
    except: return False

# === NEWS - 5 SOURCES ===
def parse_news_item(x):
    try:
        title = x.get("title") or x.get("event") or ""
        country = x.get("country") or x.get("currency") or ""
        impact = x.get("impact") or x.get("importance") or ""
        if str(impact)=="3" or str(impact).lower()=="high": impact="High"
        elif str(impact)=="2": impact="Medium"
        elif str(impact)=="1": impact="Low"
        date_s = x.get("date") or ""
        time_s = x.get("time") or ""
        if "-" in date_s and len(date_s)==10 and date_s[4]=="-":
            y,m,d = date_s.split("-"); date_s = f"{m}-{d}-{y}"
        if time_s and len(time_s)==5: time_s = time_s+":00"
        return {"date": date_s, "time": time_s, "country": country, "title": title, "impact": impact, "forecast": x.get("forecast") or "N/A", "actual": x.get("actual") or ""}
    except: return None

def fetch_news():
    import time as tm
    global NEWS_CACHE
    if tm.time() - NEWS_CACHE["time"] < 300 and NEWS_CACHE["data"]:
        return NEWS_CACHE["data"]
    urls = [
        "https://nfs.faireconomy.media/ff_calendar_thisweek.json",
        "https://www.forexfactory.com/ff_calendar_thisweek.json",
        "https://api.allorigins.win/raw?url=https://nfs.faireconomy.media/ff_calendar_thisweek.json",
        "https://api.codetabs.com/v1/proxy?quest=https://nfs.faireconomy.media/ff_calendar_thisweek.json",
        "https://corsproxy.io/?url=https%3A%2F%2Fnfs.faireconomy.media%2Fff_calendar_thisweek.json",
    ]
    headers = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
    for url in urls:
        try:
            r = requests.get(url, headers=headers, timeout=10)
            txt = r.text.strip()
            if r.status_code==200 and txt.startswith("["):
                raw = r.json(); cleaned=[]
                for item in raw:
                    p = parse_news_item(item)
                    if p and p["title"]: cleaned.append(p)
                if len(cleaned)>5:
                    print(f"✅ NEWS OK {len(cleaned)} from {url[:40]}")
                    NEWS_CACHE = {"time": tm.time(), "data": cleaned}
                    return cleaned
        except Exception as e: print(f"Fail {url[:30]}: {e}")
    if NEWS_CACHE["data"]: return NEWS_CACHE["data"]
    print("ALL NEWS FAILED")
    return []

def parse_news_time(item):
    try:
        naive = datetime.strptime(f"{item.get('date')} {item.get('time')}", "%m-%d-%Y %H:%M:%S")
        et_to_utc = (naive + timedelta(hours=5)).replace(tzinfo=timezone.utc)
        as_utc = naive.replace(tzinfo=timezone.utc)
        return et_to_utc, as_utc
    except: return None, None

# === MEMBER COMMANDS - EVERYBODY ===
async def help_c(u,c):
    add_group(u.effective_chat.id)
    await u.message.reply_text("EMMAKELLY ACADEMY BOT\n\nMEMBERS: /help /commands /rules /setups /birthday\nADMINS: /announce /pin /warn /mute /unmute /ban /unban /force_news")
async def commands_c(u,c):
    add_group(u.effective_chat.id)
    if await is_admin(u,c):
        await u.message.reply_text("ADMIN COMMANDS:\n/announce /pin /warn /mute /unmute /ban /unban\n/testwelcome /testnews /testgreetings /checkapi /debug_news /force_news /birthday\n\nMEMBER COMMANDS:\n/help /commands /rules /setups /birthday")
    else:
        await u.message.reply_text("MEMBER COMMANDS:\n/help /commands /rules /setups /birthday\n\nAsk admin for other commands")
async def rules_c(u,c):
    add_group(u.effective_chat.id)
    await u.message.reply_text("📋 RULES:\n1. Be respectful\n2. No spam / No links (members only)\n3. No porn, No scams\n4. Manage your risk")
async def setups_c(u,c):
    add_group(u.effective_chat.id)
    s = load("setups.json").get("list", [])
    await u.message.reply_text("No setups yet" if not s else "\n".join(s[-5:]))
async def birthday_c(u,c):
    add_group(u.effective_chat.id)
    name = " ".join(c.args) if c.args else ""
    if u.message.reply_to_message: name = u.message.reply_to_message.from_user.first_name
    if not name: name = "Trader"
    await u.message.reply_text(f"🎂 Happy Birthday {name}!\n\nMay your year be full of green pips, clean setups and big wins. 🟢📈\n\nTrade smart, risk small, win big!\nEnjoy your day! 🎉\n- From EMMAKELLY ACADEMY")

# === ADMIN COMMANDS - ADMINS ONLY ===
async def announce_c(u,c):
    if not await is_admin(u,c): await u.message.reply_text("❌ Admins only"); return
    add_group(u.effective_chat.id)
    msg = " ".join(c.args) or (u.message.reply_to_message.text if u.message.reply_to_message else "")
    if not msg: return
    s = load("setups.json").get("list", []); s.append(msg); save("setups.json", {"list": s[-20:]})
    for gid in get_all_groups():
        try: await c.bot.send_message(chat_id=gid, text=msg)
        except: pass
async def pin_c(u,c):
    if not await is_admin(u,c): return
    if u.message.reply_to_message: await c.bot.pin_chat_message(u.effective_chat.id, u.message.reply_to_message.message_id)
async def warn_c(u,c):
    if not await is_admin(u,c): return
    if u.message.reply_to_message:
        w=load("warns.json"); k=str(u.message.reply_to_message.from_user.id); w[k]=w.get(k,0)+1; save("warns.json",w)
        await u.message.reply_text(f"⚠️ Warned {w[k]} times")
async def mute_c(u,c):
    if not await is_admin(u,c): return
    if u.message.reply_to_message: await c.bot.restrict_chat_member(u.effective_chat.id, u.message.reply_to_message.from_user.id, ChatPermissions(can_send_messages=False))
async def unmute_c(u,c):
    if not await is_admin(u,c): return
    if u.message.reply_to_message:
        p=ChatPermissions(can_send_messages=True, can_send_media_messages=True, can_send_other_messages=True, can_add_web_page_previews=True)
        await c.bot.restrict_chat_member(u.effective_chat.id, u.message.reply_to_message.from_user.id, permissions=p)
async def ban_c(u,c):
    if not await is_admin(u,c): return
    if u.message.reply_to_message: await c.bot.ban_chat_member(u.effective_chat.id, u.message.reply_to_message.from_user.id)
async def unban_c(u,c):
    if not await is_admin(u,c): return
    if c.args: await c.bot.unban_chat_member(u.effective_chat.id, int(c.args[0]))

# === WELCOME ===
async def welcome(u,c):
    add_group(u.effective_chat.id)
    for m in u.message.new_chat_members:
        if m.is_bot: continue
        tag = f"@{m.username}" if m.username else f"<a href='tg://user?id={m.id}'>{m.first_name}</a>"
        await c.bot.send_message(chat_id=u.effective_chat.id, text=f"Welcome {tag} to our Trading Community!\n\n📋 Rules: Be respectful, No spam\n💡 Manage risk\nEnjoy! 🎉", parse_mode="HTML")
async def testwelcome_c(u,c):
    if not await is_admin(u,c): return
    add_group(u.effective_chat.id); await welcome(u,c)

# === NEWS TEST / DEBUG ===
async def checkapi_c(u,c):
    if not await is_admin(u,c): await u.message.reply_text("❌ Admins only"); return
    data = fetch_news(); today = datetime.now().strftime("%m-%d-%Y")
    high = [x for x in data if "high" in str(x.get("impact")).lower() and x.get("date")==today]
    msg = f"✅ API: {len(data)} total, {len(high)} High today ({today})\nGroups: {get_all_groups()}\n\n"
    for i in (high[:8] if high else data[:8]): msg += f"{str(i.get('time',''))[:5]} {i.get('country')} - {i.get('title','')[:50]} [{i.get('impact')}] Actual:{i.get('actual')}\n"
    if not data: msg += "\n❌ NO DATA - Check Render logs"
    await u.message.reply_text(msg[:4000])
async def debug_news_c(u,c):
    if not await is_admin(u,c): return
    data = fetch_news(); now_utc = datetime.now(timezone.utc); now_wat = datetime.now(WAT)
    msg = f"DEBUG\nUTC: {now_utc.strftime('%H:%M %m-%d-%Y')}\nWAT: {now_wat.strftime('%H:%M %m-%d-%Y')}\nTotal: {len(data)}\n\nNext High:\n"
    for i in data:
        if "high" not in str(i.get("impact")).lower(): continue
        et_utc, as_utc = parse_news_time(i)
        if not et_utc: continue
        for et in [et_utc, as_utc]:
            diff = (et-now_utc).total_seconds()/60
            if -60 < diff < 300:
                msg += f"{i.get('country')} {i.get('title')[:30]} {i.get('date')} {i.get('time')} diff {int(diff)}m\n"; break
    await u.message.reply_text(msg[:4000] if msg else "No upcoming high news")
async def force_news_c(u,c):
    if not await is_admin(u,c): return
    data = fetch_news(); today = datetime.now().strftime("%m-%d-%Y")
    high = [x for x in data if "high" in str(x.get("impact")).lower() and x.get("date")==today]
    if not high: high = [{"country":"USD","title":"Test High News (Force)","time":"13:30:00","date":today,"forecast":"N/A","actual":""}]
    for i in high[:3]:
        txt = f"🚨 HIGH IMPACT NEWS ALERT (FORCE) 🚨\n\n💱 {i.get('country')}\n📰 {i.get('title')}\n⏰ {i.get('time')} | Forecast: {i.get('forecast')}"
        for gid in get_all_groups():
            try: await c.bot.send_message(chat_id=gid, text=txt)
            except: pass
    await u.message.reply_text(f"✅ Forced {len(high[:3])} news to {len(get_all_groups())} groups")
async def testnews_c(u,c):
    if not await is_admin(u,c): return
    add_group(u.effective_chat.id)
    for gid in get_all_groups():
        try:
            await c.bot.send_message(chat_id=gid, text="🚨 HIGH IMPACT NEWS ALERT (TEST) 🚨\n\n💱 USD\n📰 Non-Farm Payrolls\n⏰ 07:30 PM WAT (in 10 mins)")
            await c.bot.send_message(chat_id=gid, text="📢 NEWS RESULT OUT (TEST) 📢\n\n💱 USD\n📰 Non-Farm Payrolls\n📊 Actual: 200K")
        except: pass
    await u.message.reply_text(f"Sent to {len(get_all_groups())} groups")
async def testgreetings_c(u,c):
    if not await is_admin(u,c): return
    add_group(u.effective_chat.id)
    for gid in get_all_groups():
        try:
            await c.bot.send_message(chat_id=gid, text="💹 Happy New Week Traders! (TEST)")
            await c.bot.send_message(chat_id=gid, text="🎉 Happy Weekend Traders! (TEST)")
            await c.bot.send_message(chat_id=gid, text=f"🗓️ Happy New Month - {datetime.now(WAT).strftime('%B %Y')}! (TEST)")
            await c.bot.send_message(chat_id=gid, text="🎂 Happy Birthday Trader! (TEST) May your year be full of green pips! 🟢📈")
        except: pass
    await u.message.reply_text(f"✅ Sent to {len(get_all_groups())} groups")

# === AUTO DELETE LINK - ADMINS ONLY CAN SEND ===
async def dellink(u,c):
    if not u.message: return
    chat_id = u.effective_chat.id; add_group(chat_id)
    if await is_group_admin_id(u.effective_user.id, chat_id, c.bot): return
    text = (u.message.text or "") + (u.message.caption or ""); text_low = text.lower()
    is_link = False
    if any(x in text_low for x in ["http://","https://","t.me/","www.",".com",".io",".net",".org","telegram.me","bit.ly"]): is_link=True
    entities = (u.message.entities or []) + (u.message.caption_entities or [])
    for ent in entities:
        if ent.type in ["url","text_link"]: is_link=True
    if is_link:
        try: await u.message.delete()
        except: pass

# === NEWS AUTO ALERT - EVERY 30s ===
async def check_news_before(c):
    try:
        data = fetch_news(); now = datetime.now(timezone.utc)
        for i in data:
            if "high" not in str(i.get("impact")).lower(): continue
            if i.get("time") in ["All Day","",None]: continue
            et_utc, as_utc = parse_news_time(i)
            if not et_utc: continue
            for et in [et_utc, as_utc]:
                diff = (et-now).total_seconds()/60
                key = f"{i.get('date')}{i.get('time')}{i.get('title')}"
                if 5 <= diff <= 20 and key not in alerted_before:
                    alerted_before.add(key)
                    wt = et.astimezone(WAT).strftime('%I:%M %p WAT')
                    txt = f"🚨 HIGH IMPACT NEWS ALERT 🚨\n\n💱 {i.get('country')}\n📰 {i.get('title')}\n⏰ {wt} (in {int(diff)} mins)\n📊 Forecast: {i.get('forecast') or 'N/A'}\n\n⚠️ Avoid trading {i.get('country')} pairs!"
                    for gid in get_all_groups():
                        try: await c.bot.send_message(chat_id=gid, text=txt)
                        except: pass
                    break
    except Exception as e: print(f"Before error: {e}")
async def check_news_after(c):
    try:
        data = fetch_news(); now = datetime.now(timezone.utc)
        for i in data:
            if "high" not in str(i.get("impact")).lower(): continue
            if not i.get("actual"): continue
            if i.get("time") in ["All Day","",None]: continue
            et_utc, as_utc = parse_news_time(i)
            if not et_utc: continue
            for et in [et_utc, as_utc]:
                diff = (now-et).total_seconds()/60
                key = f"{i.get('date')}{i.get('time')}{i.get('title')}_after"
                if 0 <= diff <= 15 and key not in alerted_after:
                    alerted_after.add(key)
                    txt = f"📢 NEWS RESULT OUT 📢\n\n💱 {i.get('country')}\n📰 {i.get('title')}\n📊 Actual: {i.get('actual')} | Forecast: {i.get('forecast') or 'N/A'}\n\nMarket go move now! 📈"
                    for gid in get_all_groups():
                        try: await c.bot.send_message(chat_id=gid, text=txt)
                        except: pass
                    break
    except Exception as e: print(f"After error: {e}")

# === GREETINGS AUTO ===
async def sunday_greeting(c):
    txt = "💹 Happy New Week Traders! May your setups hit TP! Let's get those green pips! 🟢📈"
    for gid in get_all_groups():
        try: await c.bot.send_message(chat_id=gid, text=txt)
        except: pass
async def friday_greeting(c):
    txt = "🎉 Happy Weekend Traders! Take a break, review your trades and come back stronger! 💪📊"
    for gid in get_all_groups():
        try: await c.bot.send_message(chat_id=gid, text=txt)
        except: pass
async def new_month_greeting(c):
    if datetime.now(WAT).day == 1:
        txt = f"🗓️ Happy New Month - {datetime.now(WAT).strftime('%B %Y')}! Welcome to a month of Green Pips! 🟢💹"
        for gid in get_all_groups():
            try: await c.bot.send_message(chat_id=gid, text=txt)
            except: pass

def main():
    try: requests.get(f"https://api.telegram.org/bot{TOKEN}/deleteWebhook?drop_pending_updates=True", timeout=5)
    except: pass
    app = ApplicationBuilder().token(TOKEN).build()
    app.add_handler(CommandHandler("help", help_c))
    app.add_handler(CommandHandler("commands", commands_c))
    app.add_handler(CommandHandler("rules", rules_c))
    app.add_handler(CommandHandler("setups", setups_c))
    app.add_handler(CommandHandler("birthday", birthday_c))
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
    app.add_handler(CommandHandler("debug_news", debug_news_c))
    app.add_handler(CommandHandler("force_news", force_news_c))
    app.add_handler(CommandHandler("testgreetings", testgreetings_c))
    app.add_handler(MessageHandler(filters.StatusUpdate.NEW_CHAT_MEMBERS, welcome))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, dellink))
    app.add_handler(MessageHandler(filters.CAPTION & ~filters.COMMAND, dellink))
    app.job_queue.run_repeating(check_news_before, interval=30, first=10)
    app.job_queue.run_repeating(check_news_after, interval=30, first=20)
    app.job_queue.run_daily(sunday_greeting, time=time(18,0,0, tzinfo=timezone.utc), days=(6,))
    app.job_queue.run_daily(friday_greeting, time=time(18,0,0, tzinfo=timezone.utc), days=(4,))
    app.job_queue.run_daily(new_month_greeting, time=time(6,0,0, tzinfo=timezone.utc))
    print("FINAL COMBINED BOT READY - Groups:", get_all_groups())
    app.run_polling()

if __name__ == "__main__": main()
