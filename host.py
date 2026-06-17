import os, sqlite3, random, time
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import *

BOT_TOKEN = "8688245845:AAHZlt5c7Ywc8MZsuCoQ9Z_KvNKZ823Haxk"
ADMIN_ID = 8644564081
CHANNEL_USERNAME = "@optgurp"
UPLOAD_DIR = "uploads"
MAX_SIZE_MB = 50

os.makedirs(UPLOAD_DIR, exist_ok=True)

db = sqlite3.connect("bot.db", check_same_thread=False)
cur = db.cursor()

cur.execute("""CREATE TABLE IF NOT EXISTS users(
 user_id INTEGER PRIMARY KEY,
 name TEXT,
 verified INTEGER DEFAULT 0,
 otp TEXT,
 otp_time INTEGER,
 banned INTEGER DEFAULT 0
)""")

cur.execute("""CREATE TABLE IF NOT EXISTS projects(
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 user_id INTEGER,
 filename TEXT,
 status TEXT DEFAULT 'approved'
)""")
db.commit()

def kb(btns):
    return InlineKeyboardMarkup(btns)

async def is_joined(context, user_id):
    try:
        m = await context.bot.get_chat_member(CHANNEL_USERNAME, user_id)
        return m.status in ["member", "administrator", "creator"]
    except:
        return False

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    cur.execute("INSERT OR IGNORE INTO users(user_id,name) VALUES(?,?)", (u.id, u.first_name))
    db.commit()

    if not await is_joined(context, u.id):
        return await update.message.reply_text(
            "Pehle channel join karo:",
            reply_markup=kb([
                [InlineKeyboardButton("Join Channel", url=f"https://t.me/{CHANNEL_USERNAME.replace('@','')}")],
                [InlineKeyboardButton("✅ Joined", callback_data="check_join")]
            ])
        )

    otp = str(random.randint(100000, 999999))
    cur.execute("UPDATE users SET otp=?, otp_time=? WHERE user_id=?", (otp, int(time.time()), u.id))
    db.commit()

    await update.message.reply_text(
        f"Your OTP: `{otp}`\n\nOTP bhejo verify karne ke liye.",
        parse_mode="Markdown"
    )

async def message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    text = update.message.text

    cur.execute("SELECT otp, otp_time, verified, banned FROM users WHERE user_id=?", (u.id,))
    row = cur.fetchone()

    if row:
        otp, otp_time, verified, banned = row

        if banned:
            return await update.message.reply_text("Aap banned ho.")

        if not verified:
            if text == otp and int(time.time()) - otp_time <= 300:
                cur.execute("UPDATE users SET verified=1 WHERE user_id=?", (u.id,))
                db.commit()
                return await main_menu(update)

            return await update.message.reply_text("Galat OTP ya OTP expire ho gaya.")

    await update.message.reply_text("Menu ke liye /menu bhejo.")

async def main_menu(update: Update):
    await update.message.reply_text(
        "Hosting Bot Menu",
        reply_markup=kb([
            [InlineKeyboardButton("📤 Upload ZIP", callback_data="upload")],
            [InlineKeyboardButton("📁 My Projects", callback_data="projects")],
            [InlineKeyboardButton("👤 Profile", callback_data="profile")],
            [InlineKeyboardButton("📞 Contact Admin", url="https://t.me/yourusername")]
        ])
    )

async def menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await main_menu(update)

async def buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    uid = q.from_user.id

    if q.data == "check_join":
        if await is_joined(context, uid):
            otp = str(random.randint(100000, 999999))
            cur.execute("UPDATE users SET otp=?, otp_time=? WHERE user_id=?", (otp, int(time.time()), uid))
            db.commit()
            await q.message.reply_text(
                f"Your OTP: `{otp}`\nOTP bhejo verify karne ke liye.",
                parse_mode="Markdown"
            )
        else:
            await q.message.reply_text("Abhi channel join nahi kiya.")

    elif q.data == "upload":
        await q.message.reply_text("ZIP file bhejo. Max size 50MB.")

    elif q.data == "projects":
        cur.execute("SELECT id, filename, status FROM projects WHERE user_id=?", (uid,))
        rows = cur.fetchall()

        if not rows:
            return await q.message.reply_text("Koi project nahi mila.")

        msg = "Your Projects:\n\n"
        for r in rows:
            msg += f"ID: {r[0]}\nFile: {r[1]}\nStatus: {r[2]}\n\n"

        await q.message.reply_text(msg)

    elif q.data == "profile":
        cur.execute("SELECT verified, banned FROM users WHERE user_id=?", (uid,))
        r = cur.fetchone()

        await q.message.reply_text(
            f"User ID: `{uid}`\nVerified: {r[0]}\nBanned: {r[1]}",
            parse_mode="Markdown"
        )

async def file_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    doc = update.message.document

    cur.execute("SELECT verified,banned FROM users WHERE user_id=?", (u.id,))
    row = cur.fetchone()

    if not row or not row[0]:
        return await update.message.reply_text("Pehle OTP verify karo: /start")

    if row[1]:
        return await update.message.reply_text("Aap banned ho.")

    if not doc.file_name.endswith(".zip"):
        return await update.message.reply_text("Sirf ZIP file allowed hai.")

    if doc.file_size > MAX_SIZE_MB * 1024 * 1024:
        return await update.message.reply_text("File 50MB se badi hai.")

    path = f"{UPLOAD_DIR}/{u.id}_{doc.file_name}"
    f = await context.bot.get_file(doc.file_id)
    await f.download_to_drive(path)

    cur.execute(
        "INSERT INTO projects(user_id,filename,status) VALUES(?,?,?)",
        (u.id, doc.file_name, "approved")
    )
    db.commit()

    await update.message.reply_text("ZIP upload ho gayi. Project automatically approve ho gaya.")

    await context.bot.send_message(
        ADMIN_ID,
        f"New ZIP Upload\nUser: {u.id}\nFile: {doc.file_name}\nStatus: Auto Approved"
    )

async def ban(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return

    if not context.args:
        return await update.message.reply_text("Use: /ban user_id")

    uid = int(context.args[0])
    cur.execute("UPDATE users SET banned=1 WHERE user_id=?", (uid,))
    db.commit()

    await update.message.reply_text("User banned.")

async def unban(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return

    if not context.args:
        return await update.message.reply_text("Use: /unban user_id")

    uid = int(context.args[0])
    cur.execute("UPDATE users SET banned=0 WHERE user_id=?", (uid,))
    db.commit()

    await update.message.reply_text("User unbanned.")

async def stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return

    cur.execute("SELECT COUNT(*) FROM users")
    users = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM projects")
    projects = cur.fetchone()[0]

    await update.message.reply_text(f"Users: {users}\nProjects: {projects}")

app = Application.builder().token(BOT_TOKEN).build()

app.add_handler(CommandHandler("start", start))
app.add_handler(CommandHandler("menu", menu))
app.add_handler(CommandHandler("ban", ban))
app.add_handler(CommandHandler("unban", unban))
app.add_handler(CommandHandler("stats", stats))

app.add_handler(CallbackQueryHandler(buttons))
app.add_handler(MessageHandler(filters.Document.ALL, file_handler))
app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, message_handler))

print("Bot started...")
app.run_polling()