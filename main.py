#!/usr/bin/env python3
# ===========================================
# LB Escrow Manager 🇮🇳 (Choreo Ready Version)
# Owner: 6847499628 | Logs: -1003089374759
# ===========================================

import logging, random, time, sqlite3, html, re, os, threading, requests
from telegram import Update, ParseMode
from telegram.ext import Updater, CommandHandler, MessageHandler, Filters, CallbackContext
from apscheduler.schedulers.background import BackgroundScheduler

# ---------------- CONFIG ----------------
BOT_TOKEN = "8492255535:AAH8eOXhjorD0ZtBwfOOSYmFoAAH13upYeU"  # Replace before deploy
OWNER_ID = 6847499628
LOG_CHANNEL_ID = -1003089374759
DB_FILE = "escrow.db"
TRADE_PREFIX = "TID"
KEEPALIVE_URL = "https://google.com"  # ping target to prevent sleep
# ----------------------------------------

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

# ========== DB INIT ==========
def get_conn():
    return sqlite3.connect(DB_FILE)

def init_db():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""CREATE TABLE IF NOT EXISTS deals (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        trade_id TEXT UNIQUE,
        buyer TEXT,
        seller TEXT,
        amount REAL,
        status TEXT,
        created_at INTEGER
    )""")
    cur.execute("""CREATE TABLE IF NOT EXISTS users (
        user_id INTEGER PRIMARY KEY
    )""")
    conn.commit()
    conn.close()

init_db()

# ========== UTILITIES ==========
def gen_trade_id():
    return TRADE_PREFIX + str(random.randint(100000, 999999))

def db_execute(q, p=(), f=False):
    conn = get_conn(); cur = conn.cursor()
    cur.execute(q, p)
    rows = cur.fetchall() if f else None
    conn.commit(); conn.close()
    return rows

def is_owner(uid): return uid == OWNER_ID

# ========== COMMANDS ==========

def start(update: Update, context: CallbackContext):
    text = (
        "✨ <b>Welcome to LB Escrow Manager 🇮🇳</b>\n"
        "Use these commands:\n\n"
        "💰 /add <amount> <@buyer> <@seller>\n"
        "✅ /close <TID>\n"
        "💸 /refund <TID>\n"
        "❌ /cancel <TID>\n"
        "📊 /stats @user\n"
        "📈 /gstats\n"
        "🧾 /mydeals\n"
        "📢 /broadcast <msg>\n"
        "👑 /adminlist\n"
        "➕ /addadmin <id>\n"
        "➖ /removeadmin <id>\n"
    )
    update.message.reply_text(text, parse_mode=ParseMode.HTML)

def id_cmd(update: Update, context: CallbackContext):
    uid = update.effective_user.id
    update.message.reply_text(f"🆔 Your ID: <code>{uid}</code>", parse_mode=ParseMode.HTML)

def add_deal(update: Update, context: CallbackContext):
    try:
        if len(context.args) < 3:
            update.message.reply_text("Usage: /add <amount> <@buyer> <@seller>")
            return
        amount = float(context.args[0])
        buyer, seller = context.args[1], context.args[2]
        tid = gen_trade_id()
        db_execute("INSERT INTO deals (trade_id,buyer,seller,amount,status,created_at) VALUES (?,?,?,?,?,?)",
                   (tid,buyer,seller,amount,"OPEN",int(time.time())))
        msg = (f"💼 <b>New Escrow Deal Created</b>\n"
               f"💰 Amount: ₹{amount}\n"
               f"🤝 Buyer: {buyer}\n"
               f"🏷️ Seller: {seller}\n"
               f"🔖 Trade ID: <code>#{tid}</code>\n"
               f"Escrowed by: @LuffyBots")
        update.message.reply_text(msg, parse_mode=ParseMode.HTML)
        context.bot.send_message(LOG_CHANNEL_ID, f"🪄 New deal #{tid} added by {update.effective_user.id}")
    except Exception as e:
        update.message.reply_text("⚠️ Error creating deal.")

def close_deal(update: Update, context: CallbackContext):
    if not context.args: return update.message.reply_text("Usage: /close <TID>")
    tid = context.args[0].lstrip("#").upper()
    db_execute("UPDATE deals SET status='CLOSED' WHERE trade_id=?", (tid,))
    update.message.reply_text(f"✅ Deal #{tid} closed successfully.")
    context.bot.send_message(LOG_CHANNEL_ID, f"✅ Deal #{tid} closed by {update.effective_user.id}")

def refund_deal(update: Update, context: CallbackContext):
    if not context.args: return update.message.reply_text("Usage: /refund <TID>")
    tid = context.args[0].lstrip("#").upper()
    db_execute("UPDATE deals SET status='REFUNDED' WHERE trade_id=?", (tid,))
    update.message.reply_text(f"💸 Deal #{tid} refunded successfully.")
    context.bot.send_message(LOG_CHANNEL_ID, f"💸 Deal #{tid} refunded.")

def cancel_deal(update: Update, context: CallbackContext):
    if not context.args: return update.message.reply_text("Usage: /cancel <TID>")
    tid = context.args[0].lstrip("#").upper()
    db_execute("UPDATE deals SET status='CANCELLED' WHERE trade_id=?", (tid,))
    update.message.reply_text(f"❌ Deal #{tid} cancelled.")
    context.bot.send_message(LOG_CHANNEL_ID, f"❌ Deal #{tid} cancelled.")

def stats(update: Update, context: CallbackContext):
    user = context.args[0] if context.args else None
    if not user:
        update.message.reply_text("Usage: /stats <@user>")
        return
    rows = db_execute("SELECT COUNT(*),SUM(amount) FROM deals WHERE buyer=? OR seller=?", (user,user), True)
    count, total = rows[0]
    update.message.reply_text(
        f"📊 Stats for {user}\n💰 Total Volume: ₹{total or 0}\n📦 Deals: {count}",
        parse_mode=ParseMode.HTML)

def gstats(update: Update, context: CallbackContext):
    rows = db_execute("SELECT COUNT(*),SUM(amount) FROM deals", fetch=True)
    count, total = rows[0]
    update.message.reply_text(
        f"🌐 Global Stats\n💰 Volume: ₹{total or 0}\n📦 Deals: {count}",
        parse_mode=ParseMode.HTML)

def mydeals(update: Update, context: CallbackContext):
    uid = "@" + update.effective_user.username
    rows = db_execute("SELECT trade_id,status,amount FROM deals WHERE buyer=? OR seller=?", (uid,uid), True)
    if not rows: return update.message.reply_text("No active deals.")
    text = "📜 Your Deals:\n" + "\n".join([f"#{r[0]} | ₹{r[2]} | {r[1]}" for r in rows])
    update.message.reply_text(text)

def keep_alive():
    def ping():
        while True:
            try: requests.get(KEEPALIVE_URL)
            except: pass
            time.sleep(300)
    threading.Thread(target=ping, daemon=True).start()

# ========== MAIN ==========
def main():
    init_db()
    keep_alive()
    updater = Updater(BOT_TOKEN, use_context=True)
    dp = updater.dispatcher

    dp.add_handler(CommandHandler("start", start))
    dp.add_handler(CommandHandler("id", id_cmd))
    dp.add_handler(CommandHandler("add", add_deal))
    dp.add_handler(CommandHandler("close", close_deal))
    dp.add_handler(CommandHandler("refund", refund_deal))
    dp.add_handler(CommandHandler("cancel", cancel_deal))
    dp.add_handler(CommandHandler("stats", stats))
    dp.add_handler(CommandHandler("gstats", gstats))
    dp.add_handler(CommandHandler("mydeals", mydeals))

    updater.start_polling()
    updater.idle()

if __name__ == "__main__":
    main()
