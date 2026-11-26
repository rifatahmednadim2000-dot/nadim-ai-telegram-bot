
import os
import logging
import sqlite3
import time
from flask import Flask, request, jsonify
import requests
from openai import OpenAI

logging.basicConfig(level=logging.INFO)
app = Flask(__name__)

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
WEBHOOK_SECRET = os.getenv("TELEGRAM_WEBHOOK_SECRET", "")
ADMIN_USER_ID = os.getenv("ADMIN_USER_ID", "").strip()

BOT_NAME = os.getenv("BOT_NAME", "Nadim AI")
DB_PATH = os.getenv("DB_PATH", "bot_data.sqlite3")

BOT_INSTRUCTIONS = os.getenv(
    "BOT_INSTRUCTIONS",
    "তুমি একজন সহায়ক AI assistant। ব্যবহারকারী বাংলায় লিখলে বাংলায়, "
    "ইংরেজিতে লিখলে ইংরেজিতে উত্তর দেবে। উত্তর পরিষ্কার, বন্ধুত্বপূর্ণ "
    "ও নির্ভুল রাখবে। নিশ্চিত না হলে তা স্পষ্ট করে বলবে।"
)

client = OpenAI(
    api_key=GROQ_API_KEY,
    base_url="https://api.groq.com/openai/v1"
) if GROQ_API_KEY else None

TELEGRAM_API = f"https://api.telegram.org/bot{BOT_TOKEN}"


def get_db():
    conn = sqlite3.connect(DB_PATH)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_id TEXT NOT NULL,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS updates (
            update_id INTEGER PRIMARY KEY
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            chat_id TEXT PRIMARY KEY,
            user_id TEXT,
            username TEXT
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )
    """)

    conn.execute("""
        INSERT OR IGNORE INTO settings (key, value)
        VALUES ('bot_enabled', '1')
    """)

    conn.commit()
    return conn


def register_user(chat_id, user):
    conn = get_db()
    conn.execute("""
        INSERT OR REPLACE INTO users (chat_id, user_id, username)
        VALUES (?, ?, ?)
    """, (
        str(chat_id),
        str(user.get("id", "")),
        user.get("username", "")
    ))
    conn.commit()
    conn.close()


def is_admin(message):
    user_id = str(message.get("from", {}).get("id", ""))
    return bool(ADMIN_USER_ID) and user_id == ADMIN_USER_ID


def bot_is_enabled():
    conn = get_db()
    row = conn.execute(
        "SELECT value FROM settings WHERE key = 'bot_enabled'"
    ).fetchone()
    conn.close()
    return row is None or row[0] == "1"


def set_bot_enabled(enabled):
    conn = get_db()
    conn.execute(
        "UPDATE settings SET value = ? WHERE key = 'bot_enabled'",
        ("1" if enabled else "0",)
    )
    conn.commit()
    conn.close()


def get_stats():
    conn = get_db()

    users = conn.execute(
        "SELECT COUNT(*) FROM users"
    ).fetchone()[0]

    messages = conn.execute(
        "SELECT COUNT(*) FROM messages WHERE role = 'user'"
    ).fetchone()[0]

    conn.close()
    return users, messages


def get_all_users():
    conn = get_db()
    rows = conn.execute(
        "SELECT chat_id FROM users"
    ).fetchall()
    conn.close()
    return [row[0] for row in rows]


def is_update_processed(update_id):
    conn = get_db()
    found = conn.execute(
        "SELECT 1 FROM updates WHERE update_id = ?",
        (update_id,)
    ).fetchone()
    conn.close()
    return found is not None


def mark_update_processed(update_id):
    conn = get_db()
    conn.execute(
        "INSERT OR IGNORE INTO updates (update_id) VALUES (?)",
        (update_id,)
    )
    conn.commit()
    conn.close()


def save_message(chat_id, role, content):
    conn = get_db()
    conn.execute(
        "INSERT INTO messages (chat_id, role, content) VALUES (?, ?, ?)",
        (str(chat_id), role, content)
    )

    conn.execute("""
        DELETE FROM messages
        WHERE chat_id = ? AND id NOT IN (
            SELECT id FROM messages
            WHERE chat_id = ?
            ORDER BY id DESC LIMIT 16
        )
    """, (str(chat_id), str(chat_id)))

    conn.commit()
    conn.close()


def get_history(chat_id):
    conn = get_db()
    rows = conn.execute("""
        SELECT role, content FROM messages
        WHERE chat_id = ?
        ORDER BY id DESC LIMIT 12
    """, (str(chat_id),)).fetchall()
    conn.close()

    return [
        {"role": role, "content": content}
        for role, content in reversed(rows)
    ]


def clear_history(chat_id):
    conn = get_db()
    conn.execute(
        "DELETE FROM messages WHERE chat_id = ?",
        (str(chat_id),)
    )
    conn.commit()
    conn.close()


def telegram_call(method, payload):
    if not BOT_TOKEN:
        logging.error("Telegram token is missing")
        return None

    try:
        response = requests.post(
            f"{TELEGRAM_API}/{method}",
            json=payload,
            timeout=20
        )
        response.raise_for_status()
        data = response.json()

        if not data.get("ok"):
            logging.error("Telegram API error: %s", data)
            return None

        return data.get("result")

    except requests.RequestException:
        logging.exception("Telegram request failed")
        return None


def send_text(chat_id, text):
    text = (text or "দুঃখিত, এখন উত্তর দিতে পারছি না।").strip()

    chunks = [
        text[i:i + 4000]
        for i in range(0, len(text), 4000)
    ] or [text]

    success = True

    for chunk in chunks:
        result = telegram_call("sendMessage", {
            "chat_id": chat_id,
            "text": chunk,
            "disable_web_page_preview": True
        })
        if result is None:
            success = False

    return success


def make_ai_reply(chat_id):
    if not client:
        return "Groq AI এখনো সেটআপ করা হয়নি।"

    messages = [
        {"role": "system", "content": BOT_INSTRUCTIONS}
    ] + get_history(chat_id)

    try:
        response = client.chat.completions.create(
            model=GROQ_MODEL,
            messages=messages,
            max_tokens=600,
            temperature=0.7
        )

        answer = response.choices[0].message.content or ""
        return answer.strip() or "দুঃখিত, উত্তর তৈরি করা যায়নি।"

    except Exception:
        logging.exception("Groq response failed")
        return "দুঃখিত, AI সেবায় সাময়িক সমস্যা হচ্ছে।"


def admin_command(chat_id, text):
    command, _, argument = text.partition(" ")
    command = command.split("@")[0].lower()
    argument = argument.strip()

    if command == "/admin":
        users, messages = get_stats()
        send_text(
            chat_id,
            "🛡️ NADIM AI ADMIN PANEL\n\n"
            f"👥 মোট ব্যবহারকারী: {users}\n"
            f"💬 মোট প্রশ্ন: {messages}\n"
            f"🤖 Bot Status: {'ON' if bot_is_enabled() else 'OFF'}\n\n"
            "Admin Commands:\n"
            "/stats - পরিসংখ্যান\n"
            "/broadcast message - সবাইকে মেসেজ\n"
            "/bot_off - Bot বন্ধ\n"
            "/bot_on - Bot চালু"
        )
        return True

    if command == "/stats":
        users, messages = get_stats()
        send_text(
            chat_id,
            f"📊 BOT STATISTICS\n\n"
            f"👥 Users: {users}\n"
            f"💬 Questions: {messages}"
        )
        return True

    if command == "/bot_off":
        set_bot_enabled(False)
        send_text(chat_id, "🔴 Bot বন্ধ করা হয়েছে।")
        return True

    if command == "/bot_on":
        set_bot_enabled(True)
        send_text(chat_id, "🟢 Bot আবার চালু করা হয়েছে।")
        return True

    if command == "/broadcast":
        if not argument:
            send_text(
                chat_id,
                "ব্যবহার:\n/broadcast তোমার Announcement"
            )
            return True

        users = get_all_users()
        sent = 0
        failed = 0

        for user_chat_id in users:
            if send_text(user_chat_id, "📢 ADMIN ANNOUNCEMENT\n\n" + argument):
                sent += 1
            else:
                failed += 1

            time.sleep(0.05)

        send_text(
            chat_id,
            f"📢 Broadcast শেষ!\n\n"
            f"সফল: {sent}\n"
            f"ব্যর্থ: {failed}"
        )
        return True

    return False


def handle_message(message):
    chat_id = message.get("chat", {}).get("id")
    text = (message.get("text") or "").strip()

    if not chat_id or not text:
        return

    register_user(chat_id, message.get("from", {}))

    if text.startswith("/") and is_admin(message):
        if admin_command(chat_id, text):
            return

    if text.startswith("/admin") or text.startswith("/stats"):
        if not is_admin(message):
            send_text(chat_id, "⛔ এই কমান্ড শুধু Admin ব্যবহার করতে পারবেন।")
            return

    if text.startswith("/start"):
        send_text(
            chat_id,
            f"আসসালামু আলাইকুম! 👋 আমি {BOT_NAME}।\n\n"
            "আমি বাংলা ও English—দুই ভাষায় কথা বলতে পারি।\n"
            "যেকোনো প্রশ্ন লিখে পাঠাও।"
        )
        return

    if text.startswith("/help"):
        send_text(
            chat_id,
            "আমাকে যেকোনো প্রশ্ন করতে পারো।\n"
            "বাংলা ও English দুটোই সমর্থিত।\n\n"
            "/reset - আগের কথোপকথন মুছে ফেলো"
        )
        return

    if text.startswith("/reset"):
        clear_history(chat_id)
        send_text(chat_id, "তোমার কথোপকথন মুছে দেওয়া হয়েছে। 😊")
        return

    if text.startswith("/"):
        send_text(chat_id, "এই কমান্ডটি চিনি না। /help লিখে দেখো।")
        return

    if not bot_is_enabled() and not is_admin(message):
        send_text(chat_id, "🔴 Bot বর্তমানে সাময়িকভাবে বন্ধ আছে।")
        return

    telegram_call(
        "sendChatAction",
        {"chat_id": chat_id, "action": "typing"}
    )

    save_message(chat_id, "user", text)
    answer = make_ai_reply(chat_id)
    send_text(chat_id, answer)
    save_message(chat_id, "assistant", answer)


@app.get("/")
def home():
    return jsonify({
        "status": "online",
        "bot": BOT_NAME,
        "service": "Telegram Groq AI Bot"
    })


@app.get("/health")
def health():
    return jsonify({"ok": True}), 200


@app.post("/webhook")
def webhook():
    if WEBHOOK_SECRET:
        received = request.headers.get(
            "X-Telegram-Bot-Api-Secret-Token", ""
        )
        if received != WEBHOOK_SECRET:
            return "Forbidden", 403

    update = request.get_json(silent=True) or {}
    update_id = update.get("update_id")

    if update_id is not None and is_update_processed(update_id):
        return "OK", 200

    try:
        message = update.get("message") or update.get("edited_message")

        if message:
            handle_message(message)

        if update_id is not None:
            mark_update_processed(update_id)

    except Exception:
        logging.exception("Could not process Telegram update")
        if update_id is not None:
            mark_update_processed(update_id)

    return "OK", 200


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.getenv("PORT", "10000"))
    )
