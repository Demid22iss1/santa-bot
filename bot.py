import logging
import sqlite3
from telegram import Update, ReplyKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder, CommandHandler, MessageHandler,
    ContextTypes, filters, ConversationHandler
)

# States
ASK_WISH, ASK_NOWISH = range(2)

# Registration flag
registration_open = True

logging.basicConfig(level=logging.INFO)

# --- DB SETUP ---
def init_db():
    conn = sqlite3.connect('santa.db')
    cur = conn.cursor()
    cur.execute('''CREATE TABLE IF NOT EXISTS participants (
        user_id INTEGER PRIMARY KEY,
        number INTEGER,
        wish TEXT,
        nowish TEXT
    )''')
    conn.commit()
    conn.close()


def add_participant(user_id, number):
    conn = sqlite3.connect('santa.db')
    cur = conn.cursor()
    cur.execute("INSERT INTO participants (user_id, number) VALUES (?, ?)", (user_id, number))
    conn.commit()
    conn.close()


def update_wish(user_id, wish):
    conn = sqlite3.connect('santa.db')
    cur = conn.cursor()
    cur.execute("UPDATE participants SET wish=? WHERE user_id=?", (wish, user_id))
    conn.commit()
    conn.close()


def update_nowish(user_id, nowish):
    conn = sqlite3.connect('santa.db')
    cur = conn.cursor()
    cur.execute("UPDATE participants SET nowish=? WHERE user_id=?", (nowish, user_id))
    conn.commit()
    conn.close()


def get_all():
    conn = sqlite3.connect('santa.db')
    cur = conn.cursor()
    cur.execute("SELECT user_id, number, wish, nowish FROM participants ORDER BY number")
    data = cur.fetchall()
    conn.close()
    return data


def get_next_number():
    conn = sqlite3.connect('santa.db')
    cur = conn.cursor()
    cur.execute("SELECT MAX(number) FROM participants")
    row = cur.fetchone()
    conn.close()
    return (row[0] or 0) + 1


# --- BOT LOGIC ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    kb = ReplyKeyboardMarkup([["Участвовать 🎄"]], resize_keyboard=True)
    await update.message.reply_text(
        "Привет! Это бот тайного санты WELCOME HOME!\n"
        "Нажми кнопку, чтобы участвовать.",
        reply_markup=kb
    )

async def join(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global registration_open
    user_id = update.effective_user.id

    if not registration_open:
        return await update.message.reply_text("Регистрация закрыта!")

    # Check duplicate
    for uid, num, *_ in get_all():
        if uid == user_id:
            return await update.message.reply_text("Ты уже участвуешь!")

    number = get_next_number()
    add_participant(user_id, number)

    await update.message.reply_text("Что ты хочешь получить? 🎁")
    return ASK_WISH


async def ask_wish(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    update_wish(user_id, update.message.text)
    await update.message.reply_text("Теперь напиши, что НЕ хочешь получить ❌")
    return ASK_NOWISH


async def ask_nowish(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    update_nowish(user_id, update.message.text)

    # Get number
    for uid, num, *_ in get_all():
        if uid == user_id:
            await update.message.reply_text(f"Готово! Ты участник №{num}. Жди распределения.")
            break

    return ConversationHandler.END


async def close(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global registration_open
    registration_open = False
    await update.message.reply_text("Регистрация закрыта.")


async def assign(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if registration_open:
        return await update.message.reply_text("Сначала закрой регистрацию: /close")

    import random
    data = get_all()
    numbers = [row[1] for row in data]
    shuffled = numbers[:]
    random.shuffle(shuffled)

    if len(numbers) > 1:
        if any(a == b for a, b in zip(numbers, shuffled)):
            shuffled = shuffled[1:] + shuffled[:1]

    # Send assignments
    for (user_id, num, wish, nowish), target in zip(data, shuffled):
        # Find target wish
        for target_uid, tnum, twish, tnowish in data:
            if tnum == target:
                await context.bot.send_message(
                    chat_id=user_id,
                    text=(
                        f"Твой получатель — №{target}!"
                        f"Хочет: {twish}"
                        f"Не хочет: {tnowish}"
                    )
                )
                break

    await update.message.reply_text("Пары разосланы!")


async def debug(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(str(get_all()))


# --- MAIN ---
def main():
    init_db()
    TOKEN = "8424323102:AAFasSNGZa8s2ulDmt5nEdBVB7NtY8XzXYA"
    app = ApplicationBuilder().token(TOKEN).build()

    conv = ConversationHandler(
        entry_points=[
            MessageHandler(filters.Regex("^(Участвовать 🎄)$"), join),
            CommandHandler("join", join)
        ],
        states={
            ASK_WISH: [MessageHandler(filters.TEXT & ~filters.COMMAND, ask_wish)],
            ASK_NOWISH: [MessageHandler(filters.TEXT & ~filters.COMMAND, ask_nowish)],
        },
        fallbacks=[CommandHandler("start", start)]
    )

    app.add_handler(CommandHandler("start", start))
    app.add_handler(conv)
    app.add_handler(CommandHandler("close", close))
    app.add_handler(CommandHandler("assign", assign))
    app.add_handler(CommandHandler("debug", debug))

    app.run_polling()


if __name__ == "__main__":
    main()
