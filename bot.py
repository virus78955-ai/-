import os
import json
import logging
from datetime import datetime
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, MessageHandler,
    CallbackQueryHandler, ContextTypes, filters
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

TOKEN = os.getenv("BOT_TOKEN", "8773663822:AAEtVrN-IRTQi5E3QsRQihSxuYhf-6hQrBY")
DATA_FILE = "data.json"

MONTHS_UK = ["Січень","Лютий","Березень","Квітень","Травень","Червень",
             "Липень","Серпень","Вересень","Жовтень","Листопад","Грудень"]

# ── DATA ──────────────────────────────────────────────────────────────
def load_data():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return []

def save_data(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def today_str():
    return datetime.now().strftime("%d.%m.%Y")

def month_of(entry):
    try:
        d, m, y = entry["date"].split(".")
        return int(m) - 1
    except:
        return datetime.now().month - 1

def next_id(data):
    return max((e["id"] for e in data), default=0) + 1

# ── KEYBOARDS ─────────────────────────────────────────────────────────
def main_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("➕ Нова заявка",      callback_data="new")],
        [InlineKeyboardButton("📋 Журнал",           callback_data="journal"),
         InlineKeyboardButton("📊 Зведення",         callback_data="summary")],
        [InlineKeyboardButton("🔍 Пошук за №наряду", callback_data="search")],
    ])

def months_keyboard():
    rows = []
    for i in range(0, 12, 3):
        rows.append([
            InlineKeyboardButton(MONTHS_UK[j], callback_data=f"month_{j}")
            for j in range(i, min(i+3, 12))
        ])
    rows.append([InlineKeyboardButton("🔙 Назад", callback_data="back")])
    return InlineKeyboardMarkup(rows)

def entry_keyboard(entry_id):
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("✏️ Редагувати", callback_data=f"edit_{entry_id}"),
         InlineKeyboardButton("🗑️ Видалити",   callback_data=f"delete_{entry_id}")],
        [InlineKeyboardButton("🔙 До журналу", callback_data="journal")],
    ])

def edit_keyboard(entry_id):
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🔧 Вид робіт",    callback_data=f"editfield_{entry_id}_workType"),
         InlineKeyboardButton("🚗 Автомобіль",   callback_data=f"editfield_{entry_id}_car")],
        [InlineKeyboardButton("🎨 Колір",        callback_data=f"editfield_{entry_id}_color"),
         InlineKeyboardButton("📋 №наряду",      callback_data=f"editfield_{entry_id}_orderNum")],
        [InlineKeyboardButton("💵 Вартість",     callback_data=f"editfield_{entry_id}_price"),
         InlineKeyboardButton("📅 Дата",         callback_data=f"editfield_{entry_id}_date")],
        [InlineKeyboardButton("🔙 Назад",        callback_data=f"entry_{entry_id}")],
    ])

# ── FORMAT ────────────────────────────────────────────────────────────
def format_entry(e, show_date=True):
    lines = [f"🔧 *{e['workType']}*"]
    lines.append(f"🚗 {e['car']}  |  🎨 {e['color']}")
    lines.append(f"📋 №{e['orderNum']}")
    if e.get("price"):
        lines.append(f"💵 {e['price']} zł")
    if show_date:
        lines.append(f"📅 {e['date']}")
    lines.append(f"🕐 *В процесі*")
    return "\n".join(lines)

# ── HANDLERS ──────────────────────────────────────────────────────────
async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    data = load_data()
    await update.message.reply_text(
        "👋 Вітаю! Це журнал заявок автосервісу.\n\n"
        "Щоб додати заявку — просто напишіть:\n"
        "`Вид роботи, Модель, Колір, №наряду`\n\n"
        "_Приклад:_ `Мийка, Toyota Camry, Чорний, 1042`\n"
        "_З ціною та датою:_ `Мийка, Toyota Camry, Чорний, 1042, 850, 14.03.2026`\n\n"
        f"📊 Всього заявок: *{len(data)}*",
        parse_mode="Markdown",
        reply_markup=main_keyboard()
    )

async def handle_callback(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    data_cb = q.data

    # ── BACK / MAIN MENU
    if data_cb in ("back", "menu"):
        data = load_data()
        await q.edit_message_text(
            f"🏠 Головне меню\n📊 Всього заявок: *{len(data)}*",
            parse_mode="Markdown",
            reply_markup=main_keyboard()
        )

    # ── NEW ENTRY PROMPT
    elif data_cb == "new":
        ctx.user_data["awaiting"] = "new_entry"
        await q.edit_message_text(
            "➕ *Нова заявка*\n\n"
            "Введіть дані через кому:\n"
            "`Вид роботи, Модель, Колір, №наряду`\n\n"
            "_Опціонально додайте ціну та дату:_\n"
            "`Мийка, Toyota Camry, Чорний, 1042, 850, 14.03.2026`",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("🔙 Скасувати", callback_data="back")
            ]])
        )

    # ── JOURNAL → MONTH SELECT
    elif data_cb == "journal":
        await q.edit_message_text(
            "📋 *Журнал заявок*\n\nОберіть місяць:",
            parse_mode="Markdown",
            reply_markup=months_keyboard()
        )

    # ── MONTH ENTRIES
    elif data_cb.startswith("month_"):
        month_idx = int(data_cb.split("_")[1])
        data = load_data()
        entries = [e for e in data if month_of(e) == month_idx]

        if not entries:
            await q.edit_message_text(
                f"📋 *{MONTHS_UK[month_idx]}*\n\nЗаписів немає.",
                parse_mode="Markdown",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("🔙 Назад", callback_data="journal")
                ]])
            )
            return

        # Group by date
        groups = {}
        for e in entries:
            groups.setdefault(e["date"], []).append(e)

        text = f"📋 *{MONTHS_UK[month_idx]}* — {len(entries)} заявок\n\n"
        buttons = []
        for date in sorted(groups.keys(), reverse=True):
            text += f"📅 *{date}*\n"
            for e in groups[date]:
                text += f"  🔧 {e['workType']} | 🚗 {e['car']} | №{e['orderNum']}\n"
                buttons.append([InlineKeyboardButton(
                    f"№{e['orderNum']} · {e['workType'][:20]}",
                    callback_data=f"entry_{e['id']}"
                )])
            text += "\n"

        buttons.append([InlineKeyboardButton("🔙 Назад", callback_data="journal")])
        await q.edit_message_text(
            text, parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup(buttons)
        )

    # ── SINGLE ENTRY VIEW
    elif data_cb.startswith("entry_"):
        entry_id = int(data_cb.split("_")[1])
        data = load_data()
        e = next((x for x in data if x["id"] == entry_id), None)
        if not e:
            await q.edit_message_text("❌ Запис не знайдено.", reply_markup=main_keyboard())
            return
        await q.edit_message_text(
            f"📄 *Деталі заявки*\n\n{format_entry(e)}",
            parse_mode="Markdown",
            reply_markup=entry_keyboard(entry_id)
        )

    # ── DELETE
    elif data_cb.startswith("delete_"):
        entry_id = int(data_cb.split("_")[1])
        data = load_data()
        data = [e for e in data if e["id"] != entry_id]
        save_data(data)
        await q.edit_message_text(
            "🗑️ Запис видалено.",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("📋 До журналу", callback_data="journal"),
                InlineKeyboardButton("🏠 Меню",       callback_data="back"),
            ]])
        )

    # ── EDIT ENTRY MENU
    elif data_cb.startswith("edit_"):
        entry_id = int(data_cb.split("_")[1])
        data = load_data()
        e = next((x for x in data if x["id"] == entry_id), None)
        if not e:
            await q.edit_message_text("❌ Запис не знайдено.", reply_markup=main_keyboard())
            return
        await q.edit_message_text(
            f"✏️ *Редагування заявки*\n\n{format_entry(e)}\n\nЩо змінити?",
            parse_mode="Markdown",
            reply_markup=edit_keyboard(entry_id)
        )

    # ── EDIT SPECIFIC FIELD
    elif data_cb.startswith("editfield_"):
        _, entry_id_str, field = data_cb.split("_", 2)
        entry_id = int(entry_id_str)
        field_names = {
            "workType": "вид робіт (наприклад: Мийка)",
            "car":      "модель авто (наприклад: Toyota Camry)",
            "color":    "колір авто (наприклад: Чорний)",
            "orderNum": "номер наряду (наприклад: 1042)",
            "price":    "вартість в zł (наприклад: 850)",
            "date":     "дату у форматі дд.мм.рррр",
        }
        ctx.user_data["awaiting"] = f"edit_{entry_id}_{field}"
        await q.edit_message_text(
            f"✏️ Введіть новий *{field_names.get(field, field)}*:",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("🔙 Скасувати", callback_data=f"edit_{entry_id}")
            ]])
        )

    # ── SUMMARY
    elif data_cb == "summary":
        data = load_data()
        text = "📊 *Зведення за 2026 рік*\n\n"
        total_count = 0
        total_price = 0.0
        for i, month in enumerate(MONTHS_UK):
            mes = [e for e in data if month_of(e) == i]
            price = sum(float(e.get("price") or 0) for e in mes)
            total_count += len(mes)
            total_price += price
            if len(mes) > 0:
                text += f"*{month}:* {len(mes)} заявок  |  {price:.2f} zł\n"
            else:
                text += f"{month}: —\n"
        text += f"\n💰 *РАЗОМ: {total_count} заявок  |  {total_price:.2f} zł*"
        await q.edit_message_text(
            text, parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("🔙 Назад", callback_data="back")
            ]])
        )

    # ── SEARCH PROMPT
    elif data_cb == "search":
        ctx.user_data["awaiting"] = "search"
        await q.edit_message_text(
            "🔍 *Пошук за номером наряду*\n\nВведіть номер:",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("🔙 Скасувати", callback_data="back")
            ]])
        )

async def handle_message(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    awaiting = ctx.user_data.get("awaiting", "")

    # ── SEARCH
    if awaiting == "search":
        ctx.user_data.pop("awaiting", None)
        data = load_data()
        results = [e for e in data if text.lower() in e["orderNum"].lower()]
        if not results:
            await update.message.reply_text(
                f"🔍 За №{text} нічого не знайдено.",
                reply_markup=main_keyboard()
            )
        else:
            buttons = [[InlineKeyboardButton(
                f"№{e['orderNum']} · {e['workType'][:20]} · {e['date']}",
                callback_data=f"entry_{e['id']}"
            )] for e in results]
            buttons.append([InlineKeyboardButton("🔙 Меню", callback_data="back")])
            await update.message.reply_text(
                f"🔍 Знайдено *{len(results)}* заявок за №{text}:",
                parse_mode="Markdown",
                reply_markup=InlineKeyboardMarkup(buttons)
            )
        return

    # ── EDIT FIELD
    if awaiting.startswith("edit_"):
        parts = awaiting.split("_")
        entry_id = int(parts[1])
        field = parts[2]
        ctx.user_data.pop("awaiting", None)
        data = load_data()
        for e in data:
            if e["id"] == entry_id:
                e[field] = text
                break
        save_data(data)
        e = next((x for x in data if x["id"] == entry_id), None)
        await update.message.reply_text(
            f"✅ Оновлено!\n\n{format_entry(e)}",
            parse_mode="Markdown",
            reply_markup=entry_keyboard(entry_id)
        )
        return

    # ── NEW ENTRY (explicit or implicit)
    if awaiting == "new_entry" or "," in text:
        ctx.user_data.pop("awaiting", None)
        parts = [p.strip() for p in text.split(",")]
        if len(parts) < 4:
            await update.message.reply_text(
                "⚠️ Потрібно мінімум 4 поля:\n`Вид роботи, Модель, Колір, №наряду`",
                parse_mode="Markdown",
                reply_markup=main_keyboard()
            )
            return
        work, car, color, order_raw = parts[0], parts[1], parts[2], parts[3]
        order_num = order_raw.lstrip("№# ")
        price = ""
        date = today_str()
        for p in parts[4:]:
            import re
            if re.match(r"^\d{1,2}\.\d{1,2}\.\d{4}$", p):
                date = p
            elif re.match(r"^\d", p):
                price = p

        data = load_data()
        entry = {
            "id": next_id(data),
            "workType": work,
            "car": car,
            "color": color,
            "orderNum": order_num,
            "price": price,
            "date": date,
        }
        data.insert(0, entry)
        save_data(data)

        reply = (
            f"✅ *Заявку додано!*\n\n"
            f"{format_entry(entry)}\n\n"
            f"📊 Всього заявок: {len(data)}"
        )
        await update.message.reply_text(
            reply, parse_mode="Markdown",
            reply_markup=entry_keyboard(entry["id"])
        )
        return

    # ── FALLBACK
    await update.message.reply_text(
        "🏠 Головне меню",
        reply_markup=main_keyboard()
    )

def main():
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(handle_callback))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    logger.info("Bot started...")
    app.run_polling()

if __name__ == "__main__":
    main()
