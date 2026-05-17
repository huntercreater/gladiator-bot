import sqlite3, time
import telebot
from telebot import types

BOT_TOKEN = "8898639674:AAELEM1Y_vv1HWjEx5Hkph8RjYSLnSIiD6I"
ADMIN_ID = 8267617385
CHANNEL_ID = "@gladiator_crmp"
CHANNEL_LINK = "https://t.me/gladiator_crmp"

bot = telebot.TeleBot(BOT_TOKEN, parse_mode="HTML")
DB = "gladiator.db"

steps = {}
temp = {}

def db():
    return sqlite3.connect(DB)

def init_db():
    con = db()
    cur = con.cursor()

    cur.execute("CREATE TABLE IF NOT EXISTS users(user_id INTEGER PRIMARY KEY, username TEXT, first_name TEXT, joined_at INTEGER)")
    cur.execute("CREATE TABLE IF NOT EXISTS admins(user_id INTEGER PRIMARY KEY)")
    cur.execute("CREATE TABLE IF NOT EXISTS owners(user_id INTEGER PRIMARY KEY)")

    cur.execute("""CREATE TABLE IF NOT EXISTS builds(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        price INTEGER DEFAULT 0,
        description TEXT,
        file TEXT,
        mega TEXT,
        google TEXT,
        yandex TEXT,
        sales INTEGER DEFAULT 0,
        is_hit INTEGER DEFAULT 0,
        is_free INTEGER DEFAULT 0,
        created_at INTEGER
    )""")

    cur.execute("""CREATE TABLE IF NOT EXISTS screenshots(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        build_id INTEGER,
        file_id TEXT,
        created_at INTEGER
    )""")

    cur.execute("CREATE TABLE IF NOT EXISTS purchases(id INTEGER PRIMARY KEY AUTOINCREMENT,user_id INTEGER,build_id INTEGER,price INTEGER,promo TEXT,created_at INTEGER)")
    cur.execute("CREATE TABLE IF NOT EXISTS promo(code TEXT PRIMARY KEY,discount INTEGER,uses_left INTEGER)")
    cur.execute("CREATE TABLE IF NOT EXISTS reviews(id INTEGER PRIMARY KEY AUTOINCREMENT,user_id INTEGER,build_id INTEGER,text TEXT,created_at INTEGER)")
    cur.execute("CREATE TABLE IF NOT EXISTS support_requests(id INTEGER PRIMARY KEY AUTOINCREMENT,user_id INTEGER,username TEXT,message TEXT,created_at INTEGER,status TEXT DEFAULT 'open')")
    cur.execute("CREATE TABLE IF NOT EXISTS support_messages(id INTEGER PRIMARY KEY AUTOINCREMENT,request_id INTEGER,sender_id INTEGER,sender_role TEXT,message TEXT,created_at INTEGER)")
    try:
        cur.execute("ALTER TABLE support_requests ADD COLUMN status TEXT DEFAULT 'open'")
    except:
        pass

    for col in ["mega TEXT", "google TEXT", "yandex TEXT", "is_free INTEGER DEFAULT 0"]:
        try:
            cur.execute("ALTER TABLE builds ADD COLUMN " + col)
        except:
            pass

    con.commit()
    con.close()

init_db()

def save_user(m):
    con = db()
    cur = con.cursor()
    cur.execute("INSERT OR IGNORE INTO users(user_id,username,first_name,joined_at) VALUES(?,?,?,?)",
                (m.chat.id, m.from_user.username or "", m.from_user.first_name or "", int(time.time())))
    con.commit()
    con.close()

def is_owner(uid):
    if uid == ADMIN_ID:
        return True
    con = db()
    cur = con.cursor()
    cur.execute("SELECT user_id FROM owners WHERE user_id=?", (uid,))
    ok = cur.fetchone()
    con.close()
    return ok is not None

def is_admin(uid):
    if is_owner(uid):
        return True
    con = db()
    cur = con.cursor()
    cur.execute("SELECT user_id FROM admins WHERE user_id=?", (uid,))
    ok = cur.fetchone()
    con.close()
    return ok is not None

def check_sub(uid):
    try:
        member = bot.get_chat_member(CHANNEL_ID, uid)
        return member.status in ["member", "administrator", "creator"]
    except Exception as e:
        print("CHECK_SUB_ERROR:", e)
        return False


def get_support_staff_ids():
    ids = set()
    ids.add(ADMIN_ID)

    con = db()
    cur = con.cursor()

    cur.execute("SELECT user_id FROM owners")
    for r in cur.fetchall():
        ids.add(r[0])

    cur.execute("SELECT user_id FROM admins")
    for r in cur.fetchall():
        ids.add(r[0])

    con.close()
    return list(ids)
def main_menu():
    kb = types.ReplyKeyboardMarkup(resize_keyboard=True)
    kb.row("👤 Мой профиль")
    kb.row("🛒 Каталог", "🔎 Поиск")
    kb.row("💸 Фильтр по цене", "🔥 Хиты продаж")
    kb.row("📦 История покупок", "⭐ Отзывы")
    kb.row("🛠 Тех поддержка")
    kb.row("⚙️ Панель администратора")
    return kb

def back_reply():
    kb = types.ReplyKeyboardMarkup(resize_keyboard=True)
    kb.row("⬅️ Назад")
    return kb

def admin_panel():
    kb = types.InlineKeyboardMarkup(row_width=2)
    kb.add(
        types.InlineKeyboardButton("➕ Добавить платную", callback_data="add_paid"),
        types.InlineKeyboardButton("🎁 Добавить бесплатную", callback_data="add_free"),
        types.InlineKeyboardButton("📦 Все сборки", callback_data="admin_builds"),
        types.InlineKeyboardButton("👥 Все пользователи", callback_data="admin_users"),
        types.InlineKeyboardButton("🖼 Скриншоты", callback_data="admin_screens"),
        types.InlineKeyboardButton("🎟 Промокод", callback_data="admin_promo"),
        types.InlineKeyboardButton("🔥 Сделать хит", callback_data="admin_hit"),
        types.InlineKeyboardButton("👑 Админы", callback_data="admin_list"),
        types.InlineKeyboardButton("📜 История запросов", callback_data="support_history"),
        types.InlineKeyboardButton("📖 Команды админа", callback_data="admin_commands")
    )
    return kb

def build_card(b):
    hit = "💥 <b>Хит продаж</b>\n" if b[9] else ""
    desc = b[3] or "Описание не указано."
    typ = "📦 Тип: Бесплатная сборка" if b[10] else "📦 Тип: Платная сборка"
    price = "" if b[10] else "\n💰 Цена: <b>{}₽</b>".format(b[2])
    date = time.strftime("%d.%m.%Y, %H:%M", time.localtime(b[11] or int(time.time())))

    return "{}<b>🍖 {}</b>\n\n{}\n\n━━━━━━━━━━━━━━━━━━━━\n{}\n👤 Автор: GLADIATOR WORKSHOP\n🗓 Обновлена: {}{}\n\n⬇️ Нажми кнопку ниже, чтобы получить сборку.".format(hit, b[1], desc, typ, date, price)

def build_buttons(build_id, is_free):
    kb = types.InlineKeyboardMarkup()
    if is_free:
        kb.add(types.InlineKeyboardButton("⬇️ Скачать сборку", callback_data="chooseget:{}".format(build_id)))
    else:
        kb.add(types.InlineKeyboardButton("🛒 Купить сборку", callback_data="buy:{}:none".format(build_id)))
        kb.add(types.InlineKeyboardButton("🎟 Ввести промокод", callback_data="promoask:{}".format(build_id)))
    kb.add(types.InlineKeyboardButton("⭐ Отзывы", callback_data="reviews:{}".format(build_id)))
    kb.add(types.InlineKeyboardButton("🖼 Скриншоты", callback_data="screens:{}".format(build_id)))
    kb.add(types.InlineKeyboardButton("⬅️ Вернуться назад", callback_data="back_main"))
    return kb

def send_file_or_link(chat_id, title, file_data):
    file_data = str(file_data or "").strip()
    if not file_data:
        bot.send_message(chat_id, "❌ Файл/ссылка не добавлены.")
        return

    if file_data.startswith("http://") or file_data.startswith("https://") or file_data.startswith("www."):
        bot.send_message(chat_id, "📥 <b>{}</b>\n\n{}".format(title, file_data))
    else:
        try:
            bot.send_document(chat_id, file_data, caption="📦 {}\n\n🎮 Приятной игры!".format(title))
        except:
            bot.send_message(chat_id, "📥 <b>{}</b>\n\n{}".format(title, file_data))

def get_build(bid):
    con = db()
    cur = con.cursor()
    cur.execute("SELECT id,name,price,description,file,mega,google,yandex,sales,is_hit,is_free,created_at FROM builds WHERE id=?", (bid,))
    b = cur.fetchone()
    con.close()
    return b

@bot.message_handler(commands=["start"])
def start(m):
    save_user(m)
    bot.send_message(m.chat.id, "⚔️ <b>Gladiator Bot</b>\n\nДобро пожаловать в магазин сборок.", reply_markup=main_menu())

@bot.message_handler(func=lambda m: m.text == "⬅️ Назад")
def back(m):
    steps.pop(m.chat.id, None)
    temp.pop(m.chat.id, None)
    bot.send_message(m.chat.id, "🏠 Главное меню:", reply_markup=main_menu())

@bot.callback_query_handler(func=lambda c: c.data == "back_main")
def back_main(c):
    bot.send_message(c.from_user.id, "🏠 Главное меню:", reply_markup=main_menu())

@bot.message_handler(func=lambda m: m.text == "⚙️ Панель администратора")
def panel(m):
    save_user(m)
    if not is_admin(m.chat.id):
        bot.send_message(m.chat.id, "❌ У тебя нет доступа.")
        return
    bot.send_message(m.chat.id, "⚙️ <b>Панель администратора</b>", reply_markup=admin_panel())

@bot.message_handler(func=lambda m: m.text == "👤 Мой профиль")
def profile(m):
    save_user(m)
    con = db()
    cur = con.cursor()
    cur.execute("SELECT COUNT(*), COALESCE(SUM(price),0) FROM purchases WHERE user_id=?", (m.chat.id,))
    buys, spent = cur.fetchone()
    con.close()
    username = "@" + m.from_user.username if m.from_user.username else "Не указан"
    bot.send_message(m.chat.id, "👤 <b>Мой профиль</b>\n\n🆔 ID: <code>{}</code>\n👤 Username: {}\n\n🛒 Покупок/скачиваний: <b>{}</b>\n💰 Потрачено: <b>{}₽</b>".format(m.chat.id, username, buys, spent))

@bot.message_handler(func=lambda m: m.text == "🛒 Каталог")
def catalog(m):
    kb = types.InlineKeyboardMarkup()
    kb.add(types.InlineKeyboardButton("🎁 Бесплатные сборки", callback_data="catalog_free"))
    kb.add(types.InlineKeyboardButton("💰 Платные сборки", callback_data="catalog_paid"))
    kb.add(types.InlineKeyboardButton("⬅️ Вернуться назад", callback_data="back_main"))
    bot.send_message(m.chat.id, "🛒 <b>Каталог сборок</b>\n\nВыбери раздел:", reply_markup=kb)

def send_build_list(chat_id, is_free):
    con = db()
    cur = con.cursor()
    cur.execute("SELECT id,name FROM builds WHERE is_free=? ORDER BY id DESC", (is_free,))
    rows = cur.fetchall()
    con.close()

    title = "📦 <b>Бесплатные сборки:</b>" if is_free else "💰 <b>Платные сборки:</b>"
    if not rows:
        bot.send_message(chat_id, "Сборок пока нет.")
        return

    kb = types.InlineKeyboardMarkup()
    n = 1
    for b in rows:
        kb.add(types.InlineKeyboardButton("{}. {}".format(n, b[1]), callback_data="showbuild:{}".format(b[0])))
        n += 1
    kb.add(types.InlineKeyboardButton("⬅️ Вернуться назад", callback_data="back_main"))
    bot.send_message(chat_id, title, reply_markup=kb)

@bot.callback_query_handler(func=lambda c: c.data == "catalog_free")
def catalog_free(c):
    send_build_list(c.from_user.id, 1)

@bot.callback_query_handler(func=lambda c: c.data == "catalog_paid")
def catalog_paid(c):
    send_build_list(c.from_user.id, 0)

@bot.callback_query_handler(func=lambda c: c.data.startswith("showbuild:"))
def show_build(c):
    bid = int(c.data.split(":")[1])
    b = get_build(bid)
    if not b:
        bot.send_message(c.from_user.id, "❌ Сборка не найдена.")
        return
    bot.send_message(c.from_user.id, build_card(b), reply_markup=build_buttons(b[0], b[10]))

@bot.callback_query_handler(func=lambda c: c.data.startswith("chooseget:"))
def choose_get(c):
    bid = int(c.data.split(":")[1])
    kb = types.InlineKeyboardMarkup()
    kb.add(types.InlineKeyboardButton("📁 Получить файл", callback_data="freefile:{}".format(bid)))
    kb.add(types.InlineKeyboardButton("🔗 Получить ссылку", callback_data="linkmenu:{}".format(bid)))
    kb.add(types.InlineKeyboardButton("⬅️ Вернуться назад", callback_data="back_main"))
    bot.send_message(c.from_user.id, "📦 <b>Выбери способ получения:</b>", reply_markup=kb)

@bot.callback_query_handler(func=lambda c: c.data.startswith("linkmenu:"))
def link_menu(c):
    bid = int(c.data.split(":")[1])
    b = get_build(bid)
    if not b:
        return

    kb = types.InlineKeyboardMarkup()
    if b[5]:
        kb.add(types.InlineKeyboardButton("🔗 Mega", callback_data="getlink:{}:mega".format(bid)))
    if b[6]:
        kb.add(types.InlineKeyboardButton("🔗 Google Disk", callback_data="getlink:{}:google".format(bid)))
    if b[7]:
        kb.add(types.InlineKeyboardButton("🔗 Yandex Disk", callback_data="getlink:{}:yandex".format(bid)))

    kb.add(types.InlineKeyboardButton("⬅️ Вернуться назад", callback_data="chooseget:{}".format(bid)))
    bot.send_message(c.from_user.id, "🔗 <b>Выбери ссылку:</b>", reply_markup=kb)

@bot.callback_query_handler(func=lambda c: c.data.startswith("getlink:"))
def get_link(c):
    _, bid, kind = c.data.split(":")
    bid = int(bid)

    if not check_sub(c.from_user.id):
        kb = types.InlineKeyboardMarkup()
        kb.add(types.InlineKeyboardButton("📢 Подписаться", url=CHANNEL_LINK))
        kb.add(types.InlineKeyboardButton("✅ Проверить", callback_data=c.data))
        bot.send_message(c.from_user.id, "❌ Сначала подпишись на канал.", reply_markup=kb)
        return

    b = get_build(bid)
    if not b:
        return

    link = {"mega": b[5], "google": b[6], "yandex": b[7]}.get(kind)
    title = {"mega": "Mega", "google": "Google Disk", "yandex": "Yandex Disk"}.get(kind)

    con = db()
    cur = con.cursor()
    cur.execute("INSERT INTO purchases(user_id,build_id,price,promo,created_at) VALUES(?,?,?,?,?)", (c.from_user.id, bid, 0, "free_link", int(time.time())))
    cur.execute("UPDATE builds SET sales=sales+1 WHERE id=?", (bid,))
    if promo != "none":
        cur.execute("UPDATE promo SET uses_left=uses_left-1 WHERE code=?", (promo,))
    con.commit()
    con.close()

    bot.send_message(c.from_user.id, "🔗 <b>{}</b>\n\n{}".format(title, link))

@bot.callback_query_handler(func=lambda c: c.data.startswith("freefile:"))
def free_file(c):
    bid = int(c.data.split(":")[1])

    if not check_sub(c.from_user.id):
        kb = types.InlineKeyboardMarkup()
        kb.add(types.InlineKeyboardButton("📢 Подписаться", url=CHANNEL_LINK))
        kb.add(types.InlineKeyboardButton("✅ Проверить", callback_data="freefile:{}".format(bid)))
        bot.send_message(c.from_user.id, "❌ Сначала подпишись на канал.", reply_markup=kb)
        return

    b = get_build(bid)
    if not b:
        return

    con = db()
    cur = con.cursor()
    cur.execute("INSERT INTO purchases(user_id,build_id,price,promo,created_at) VALUES(?,?,?,?,?)", (c.from_user.id, bid, 0, "free_file", int(time.time())))
    cur.execute("UPDATE builds SET sales=sales+1 WHERE id=?", (bid,))
    if promo != "none":
        cur.execute("UPDATE promo SET uses_left=uses_left-1 WHERE code=?", (promo,))
    con.commit()
    con.close()

    bot.send_message(c.from_user.id, "⌛ Отправляю файл...")
    send_file_or_link(c.from_user.id, b[1], b[4])

@bot.callback_query_handler(func=lambda c: c.data.startswith("screens:"))
def screens(c):
    bid = int(c.data.split(":")[1])
    con = db()
    cur = con.cursor()
    cur.execute("SELECT file_id FROM screenshots WHERE build_id=? ORDER BY id DESC", (bid,))
    rows = cur.fetchall()
    con.close()

    if not rows:
        bot.send_message(c.from_user.id, "🖼 Скриншотов пока нет.")
        return

    bot.send_message(c.from_user.id, "🖼 <b>Скриншоты сборки:</b>")
    for r in rows:
        bot.send_photo(c.from_user.id, r[0])

@bot.callback_query_handler(func=lambda c: c.data in ["add_paid", "add_free"])
def add_build(c):
    if not is_admin(c.from_user.id):
        return
    temp[c.from_user.id] = {"is_free": 1 if c.data == "add_free" else 0}
    steps[c.from_user.id] = "add_name"
    bot.send_message(c.from_user.id, "➕ Введи название сборки:", reply_markup=back_reply())

@bot.message_handler(func=lambda m: steps.get(m.chat.id) == "add_name")
def add_name(m):
    if m.text == "⬅️ Назад":
        back(m); return
    temp[m.chat.id]["name"] = m.text
    if temp[m.chat.id]["is_free"]:
        temp[m.chat.id]["price"] = 0
        steps[m.chat.id] = "add_desc"
        bot.send_message(m.chat.id, "📝 Введи описание сборки:", reply_markup=back_reply())
    else:
        steps[m.chat.id] = "add_price"
        bot.send_message(m.chat.id, "💰 Введи цену:", reply_markup=back_reply())

@bot.message_handler(func=lambda m: steps.get(m.chat.id) == "add_price")
def add_price(m):
    if m.text == "⬅️ Назад":
        back(m); return
    try:
        temp[m.chat.id]["price"] = int(m.text)
    except:
        bot.send_message(m.chat.id, "❌ Введи цену числом.")
        return
    steps[m.chat.id] = "add_desc"
    bot.send_message(m.chat.id, "📝 Введи описание сборки:", reply_markup=back_reply())

@bot.message_handler(func=lambda m: steps.get(m.chat.id) == "add_desc")
def add_desc(m):
    if m.text == "⬅️ Назад":
        back(m); return
    temp[m.chat.id]["description"] = m.text
    steps[m.chat.id] = "add_file"
    bot.send_message(m.chat.id, "📁 Отправь файл сборки документом.\n\nЕсли файла нет — напиши: <code>нет</code>", reply_markup=back_reply())

@bot.message_handler(content_types=["document"])
def add_file_doc(m):
    if steps.get(m.chat.id) == "add_file":
        temp[m.chat.id]["file"] = m.document.file_id
        steps[m.chat.id] = "add_mega"
        bot.send_message(m.chat.id, "🔗 Вставь ссылку Mega или напиши <code>нет</code>:", reply_markup=back_reply())

@bot.message_handler(func=lambda m: steps.get(m.chat.id) == "add_file")
def add_file_text(m):
    if m.text == "⬅️ Назад":
        back(m); return
    temp[m.chat.id]["file"] = "" if m.text.lower() == "нет" else m.text
    steps[m.chat.id] = "add_mega"
    bot.send_message(m.chat.id, "🔗 Вставь ссылку Mega или напиши <code>нет</code>:", reply_markup=back_reply())

@bot.message_handler(func=lambda m: steps.get(m.chat.id) == "add_mega")
def add_mega(m):
    if m.text == "⬅️ Назад":
        back(m); return
    temp[m.chat.id]["mega"] = "" if m.text.lower() == "нет" else m.text
    steps[m.chat.id] = "add_google"
    bot.send_message(m.chat.id, "🔗 Вставь ссылку Google Disk или напиши <code>нет</code>:", reply_markup=back_reply())

@bot.message_handler(func=lambda m: steps.get(m.chat.id) == "add_google")
def add_google(m):
    if m.text == "⬅️ Назад":
        back(m); return
    temp[m.chat.id]["google"] = "" if m.text.lower() == "нет" else m.text
    steps[m.chat.id] = "add_yandex"
    bot.send_message(m.chat.id, "🔗 Вставь ссылку Yandex Disk или напиши <code>нет</code>:", reply_markup=back_reply())

@bot.message_handler(func=lambda m: steps.get(m.chat.id) == "add_yandex")
def add_yandex(m):
    if m.text == "⬅️ Назад":
        back(m); return
    temp[m.chat.id]["yandex"] = "" if m.text.lower() == "нет" else m.text
    steps[m.chat.id] = "add_screens"
    temp[m.chat.id]["screens"] = []

    kb = types.InlineKeyboardMarkup()
    kb.add(types.InlineKeyboardButton("✅ Закончить добавление", callback_data="finish_build"))
    bot.send_message(m.chat.id, "🖼 Теперь отправь скриншоты сборки фото.\n\nМожно несколько штук. Когда закончишь — нажми кнопку ниже.", reply_markup=kb)

@bot.message_handler(content_types=["photo"])
def add_screen_photo(m):
    if steps.get(m.chat.id) == "add_screens":
        fid = m.photo[-1].file_id
        temp[m.chat.id]["screens"].append(fid)
        bot.send_message(m.chat.id, "✅ Скрин добавлен. Можешь отправить ещё.")

@bot.callback_query_handler(func=lambda c: c.data == "finish_build")
def finish_build(c):
    uid = c.from_user.id
    if steps.get(uid) != "add_screens":
        return

    d = temp[uid]
    con = db()
    cur = con.cursor()
    cur.execute("""INSERT INTO builds(name,price,description,file,mega,google,yandex,is_free,created_at)
                   VALUES(?,?,?,?,?,?,?,?,?)""",
                (d["name"], d["price"], d["description"], d["file"], d["mega"], d["google"], d["yandex"], d["is_free"], int(time.time())))
    build_id = cur.lastrowid

    for s in d["screens"]:
        cur.execute("INSERT INTO screenshots(build_id,file_id,created_at) VALUES(?,?,?)", (build_id, s, int(time.time())))

    con.commit()
    con.close()

    steps.pop(uid, None)
    temp.pop(uid, None)

    bot.send_message(uid, "✅ Сборка полностью добавлена.", reply_markup=main_menu())
    bot.send_message(uid, "⚙️ Панель администратора:", reply_markup=admin_panel())

@bot.callback_query_handler(func=lambda c: c.data == "admin_screens")
def admin_screens(c):
    if not is_admin(c.from_user.id):
        return
    steps[c.from_user.id] = "screen_choose"
    bot.send_message(c.from_user.id, "🖼 Введи ID сборки для управления скриншотами:", reply_markup=back_reply())

@bot.message_handler(func=lambda m: steps.get(m.chat.id) == "screen_choose")
def screen_choose(m):
    if m.text == "⬅️ Назад":
        back(m); return
    try:
        bid = int(m.text)
    except:
        bot.send_message(m.chat.id, "❌ Введи ID числом.")
        return

    temp[m.chat.id] = {"screen_build": bid}
    kb = types.InlineKeyboardMarkup()
    kb.add(types.InlineKeyboardButton("➕ Добавить скрин", callback_data="screen_add"))
    kb.add(types.InlineKeyboardButton("🧹 Очистить скрины", callback_data="screen_clear"))
    kb.add(types.InlineKeyboardButton("👁 Показать скрины", callback_data="screen_show"))
    kb.add(types.InlineKeyboardButton("⬅️ Назад", callback_data="back_main"))
    bot.send_message(m.chat.id, "🖼 <b>Скриншоты сборки ID {}</b>".format(bid), reply_markup=kb)

@bot.callback_query_handler(func=lambda c: c.data == "screen_add")
def screen_add(c):
    steps[c.from_user.id] = "screen_add_photo"
    bot.send_message(c.from_user.id, "🖼 Отправь фото-скриншот:", reply_markup=back_reply())

@bot.message_handler(content_types=["photo"], func=lambda m: steps.get(m.chat.id) == "screen_add_photo")
def screen_add_photo(m):
    bid = temp[m.chat.id]["screen_build"]
    fid = m.photo[-1].file_id
    con = db()
    cur = con.cursor()
    cur.execute("INSERT INTO screenshots(build_id,file_id,created_at) VALUES(?,?,?)", (bid, fid, int(time.time())))
    con.commit()
    con.close()
    steps.pop(m.chat.id, None)
    bot.send_message(m.chat.id, "✅ Скрин добавлен.", reply_markup=main_menu())

@bot.callback_query_handler(func=lambda c: c.data == "screen_clear")
def screen_clear(c):
    bid = temp.get(c.from_user.id, {}).get("screen_build")
    if not bid:
        return
    con = db()
    cur = con.cursor()
    cur.execute("DELETE FROM screenshots WHERE build_id=?", (bid,))
    con.commit()
    con.close()
    bot.send_message(c.from_user.id, "🧹 Скрины очищены.")

@bot.callback_query_handler(func=lambda c: c.data == "screen_show")
def screen_show_admin(c):
    bid = temp.get(c.from_user.id, {}).get("screen_build")
    if not bid:
        return
    con = db()
    cur = con.cursor()
    cur.execute("SELECT file_id FROM screenshots WHERE build_id=?", (bid,))
    rows = cur.fetchall()
    con.close()
    if not rows:
        bot.send_message(c.from_user.id, "🖼 Скриншотов нет.")
        return
    for r in rows:
        bot.send_photo(c.from_user.id, r[0])

@bot.message_handler(func=lambda m: m.text == "💸 Фильтр по цене")
def price_filter(m):
    kb = types.InlineKeyboardMarkup()
    kb.add(types.InlineKeyboardButton("💎 Сначала дорогие", callback_data="price_desc"))
    kb.add(types.InlineKeyboardButton("🪙 Сначала дешёвые", callback_data="price_asc"))
    kb.add(types.InlineKeyboardButton("⬅️ Вернуться назад", callback_data="back_main"))
    bot.send_message(m.chat.id, "💸 <b>Фильтр по цене</b>", reply_markup=kb)

@bot.callback_query_handler(func=lambda c: c.data in ["price_desc", "price_asc"])
def price_sort(c):
    order = "DESC" if c.data == "price_desc" else "ASC"
    con = db()
    cur = con.cursor()
    cur.execute("SELECT id,name,price,description,file,mega,google,yandex,sales,is_hit,is_free,created_at FROM builds WHERE is_free=0 ORDER BY price " + order)
    rows = cur.fetchall()
    con.close()
    if not rows:
        bot.send_message(c.from_user.id, "📦 Платных сборок пока нет.")
        return
    for b in rows:
        bot.send_message(c.from_user.id, build_card(b), reply_markup=build_buttons(b[0], b[10]))

@bot.message_handler(func=lambda m: m.text == "🔥 Хиты продаж")
def hits(m):
    con = db()
    cur = con.cursor()
    cur.execute("SELECT id,name,price,description,file,mega,google,yandex,sales,is_hit,is_free,created_at FROM builds WHERE is_hit=1 OR sales>=5 ORDER BY sales DESC")
    rows = cur.fetchall()
    con.close()
    if not rows:
        bot.send_message(m.chat.id, "🔥 Пока хитов нет.")
        return
    for b in rows:
        bot.send_message(m.chat.id, build_card(b), reply_markup=build_buttons(b[0], b[10]))

@bot.message_handler(func=lambda m: m.text == "🔎 Поиск")
def search_start(m):
    msg = bot.send_message(m.chat.id, "🔎 Введи название сборки:", reply_markup=back_reply())
    bot.register_next_step_handler(msg, search_finish)

def search_finish(m):
    if m.text == "⬅️ Назад":
        back(m); return
    con = db()
    cur = con.cursor()
    cur.execute("SELECT id,name,price,description,file,mega,google,yandex,sales,is_hit,is_free,created_at FROM builds WHERE name LIKE ?", ("%"+m.text+"%",))
    rows = cur.fetchall()
    con.close()
    if not rows:
        bot.send_message(m.chat.id, "❌ Ничего не найдено.", reply_markup=main_menu())
        return
    for b in rows:
        bot.send_message(m.chat.id, build_card(b), reply_markup=build_buttons(b[0], b[10]))

@bot.message_handler(func=lambda m: m.text == "🛠 Тех поддержка")
def support_start(m):
    msg = bot.send_message(m.chat.id, "🛠 Напиши сообщение, оно придёт админу:", reply_markup=back_reply())
    bot.register_next_step_handler(msg, support_finish)

def support_finish(m):
    if m.text == "⬅️ Назад":
        back(m)
        return

    username = "@" + m.from_user.username if m.from_user.username else "Не указан"

    con = db()
    cur = con.cursor()
    cur.execute(
        "INSERT INTO support_requests(user_id,username,message,created_at) VALUES(?,?,?,?)",
        (m.chat.id, username, m.text, int(time.time()))
    )
    request_id = cur.lastrowid
    cur.execute(
        "INSERT INTO support_messages(request_id,sender_id,sender_role,message,created_at) VALUES(?,?,?,?,?)",
        (request_id, m.chat.id, "user", m.text, int(time.time()))
    )
    con.commit()
    con.close()

    text = (
        "🛠 <b>Тех поддержка</b>\n\n"
        "📩 Запрос #<b>{}</b>\n\n"
        "🆔ID: <code>{}</code>\n"
        "👤Username: {}\n\n"
        "💬Сообщение:\n\n{}"
    ).format(request_id, m.chat.id, username, m.text)

    kb = types.InlineKeyboardMarkup()
    kb.add(types.InlineKeyboardButton("✉️ Ответить", callback_data="support_reply:{}".format(request_id)))
    kb.add(types.InlineKeyboardButton("✅ Закрыть запрос", callback_data="support_close:{}".format(request_id)))

    for staff_id in get_support_staff_ids():
        try:
            bot.send_message(staff_id, text, reply_markup=kb)
        except:
            pass
    bot.send_message(m.chat.id, "✅ Сообщение отправлено админу.", reply_markup=main_menu())
@bot.message_handler(func=lambda m: m.text == "📦 История покупок")
def history(m):
    con = db()
    cur = con.cursor()
    cur.execute("SELECT builds.name,purchases.price FROM purchases JOIN builds ON builds.id=purchases.build_id WHERE purchases.user_id=?", (m.chat.id,))
    rows = cur.fetchall()
    con.close()
    if not rows:
        bot.send_message(m.chat.id, "📦 Покупок пока нет.")
        return
    text = "📦 <b>История покупок:</b>\n\n"
    for r in rows:
        text += "• {} — {}₽\n".format(r[0], r[1])
    bot.send_message(m.chat.id, text)

@bot.message_handler(func=lambda m: m.text == "⭐ Отзывы")
def all_reviews(m):
    con = db()
    cur = con.cursor()
    cur.execute("SELECT builds.name,reviews.text FROM reviews JOIN builds ON builds.id=reviews.build_id ORDER BY reviews.id DESC LIMIT 15")
    rows = cur.fetchall()
    con.close()
    if not rows:
        bot.send_message(m.chat.id, "⭐ Отзывов пока нет.")
        return
    text = "⭐ <b>Отзывы:</b>\n\n"
    for r in rows:
        text += "<b>{}</b>\n{}\n\n".format(r[0], r[1])
    bot.send_message(m.chat.id, text)

@bot.callback_query_handler(func=lambda c: c.data == "admin_users")
def admin_users(c):
    if not is_admin(c.from_user.id):
        return
    con = db()
    cur = con.cursor()
    cur.execute("SELECT user_id,username,first_name FROM users ORDER BY joined_at DESC")
    users = cur.fetchall()
    text = "👥 <b>Все пользователи</b>\n\n"
    for u in users:
        uid = u[0]
        username = "@" + u[1] if u[1] else "Не указан"
        name = u[2] if u[2] else "Без имени"

        cur.execute("SELECT COUNT(*) FROM purchases JOIN builds ON builds.id=purchases.build_id WHERE purchases.user_id=? AND builds.is_free=1", (uid,))
        free_count = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM purchases JOIN builds ON builds.id=purchases.build_id WHERE purchases.user_id=? AND builds.is_free=0", (uid,))
        paid_count = cur.fetchone()[0]
        cur.execute("SELECT COALESCE(SUM(purchases.price),0) FROM purchases JOIN builds ON builds.id=purchases.build_id WHERE purchases.user_id=? AND builds.is_free=0", (uid,))
        spent = cur.fetchone()[0]

        text += "👤 <b>{}</b>\n🆔 ID: <code>{}</code>\n🔗 Username: {}\n🎁 Бесплатных скачал: <b>{}</b>\n💳 Платных купил: <b>{}</b>\n💰 Потратил: <b>{}₽</b>\n━━━━━━━━━━━━━━\n".format(name, uid, username, free_count, paid_count, spent)
    con.close()
    bot.send_message(c.from_user.id, text[:3900])

@bot.callback_query_handler(func=lambda c: c.data == "admin_builds")
def admin_builds(c):
    if not is_admin(c.from_user.id):
        return
    con = db()
    cur = con.cursor()
    cur.execute("SELECT id,name,price,is_free FROM builds ORDER BY id DESC")
    rows = cur.fetchall()
    con.close()
    if not rows:
        bot.send_message(c.from_user.id, "📦 Сборок нет.")
        return
    text = "📦 <b>Все сборки:</b>\n\n"
    for r in rows:
        text += "ID <code>{}</code> — {} — {}\n".format(r[0], r[1], "Бесплатно" if r[3] else str(r[2])+"₽")
    bot.send_message(c.from_user.id, text)

@bot.callback_query_handler(func=lambda c: c.data == "admin_promo")
def promo_panel(c):
    steps[c.from_user.id] = "promo"
    bot.send_message(c.from_user.id, "🎟 Пример: <code>GLADIATOR67 - 50</code>\n\nГде 50 — количество активаций.", reply_markup=back_reply())

@bot.message_handler(func=lambda m: steps.get(m.chat.id) == "promo")
def promo_save(m):
    if m.text == "⬅️ Назад":
        back(m)
        return

    try:
        code, uses = m.text.split("-", 1)
        code = code.strip().upper()
        uses = int(uses.strip())

        con = db()
        cur = con.cursor()
        cur.execute("INSERT OR REPLACE INTO promo(code,discount,uses_left) VALUES(?,?,?)", (code, 0, uses))
        con.commit()
        con.close()

        steps.pop(m.chat.id, None)
        bot.send_message(m.chat.id, "✅ Промокод добавлен:\n\n🎟 <b>{}</b>\n🔢 Активаций: <b>{}</b>".format(code, uses), reply_markup=main_menu())

    except:
        bot.send_message(m.chat.id, "❌ Пример: <code>GLADIATOR67 - 50</code>")
@bot.callback_query_handler(func=lambda c: c.data == "admin_hit")
def hit_panel(c):
    steps[c.from_user.id] = "hit"
    bot.send_message(c.from_user.id, "🔥 Введи ID сборки:", reply_markup=back_reply())

@bot.message_handler(func=lambda m: steps.get(m.chat.id) == "hit")
def hit_save(m):
    if m.text == "⬅️ Назад":
        back(m); return
    try:
        bid = int(m.text)
        con = db()
        cur = con.cursor()
        cur.execute("UPDATE builds SET is_hit=1 WHERE id=?", (bid,))
        con.commit()
        con.close()
        steps.pop(m.chat.id, None)
        bot.send_message(m.chat.id, "🔥 Готово.", reply_markup=main_menu())
    except:
        bot.send_message(m.chat.id, "❌ Введи ID числом.")

@bot.callback_query_handler(func=lambda c: c.data.startswith("buy:"))
def buy(c):
    _, bid, promo = c.data.split(":")
    bid = int(bid)

    if not check_sub(c.from_user.id):
        kb = types.InlineKeyboardMarkup()
        kb.add(types.InlineKeyboardButton("📢 Подписаться", url=CHANNEL_LINK))
        kb.add(types.InlineKeyboardButton("✅ Проверить", callback_data=c.data))
        bot.send_message(c.from_user.id, "❌ Перед покупкой подпишись на канал.", reply_markup=kb)
        return

    b = get_build(bid)
    if not b:
        return

    final_price = int(b[2])
    promo_text = "нет"

    con = db()
    cur = con.cursor()

    if promo != "none":
        cur.execute("SELECT code,discount,uses_left,promo_type,build_id FROM promo WHERE code=? AND uses_left>0", (promo,))
        p = cur.fetchone()

        if not p:
            con.close()
            bot.send_message(c.from_user.id, "❌ Промокод закончился или не найден.")
            return

        if p[3] == "build" and int(p[4]) != bid:
            con.close()
            bot.send_message(c.from_user.id, "❌ Этот промокод не подходит для этой сборки.")
            return

        if p[3] == "build":
            final_price = 0
        else:
            final_price = max(0, final_price - int(final_price * int(p[1]) / 100))

        promo_text = promo

    con.close()

    kb = types.InlineKeyboardMarkup()
    kb.add(types.InlineKeyboardButton("✅ Подтвердить выдачу", callback_data="approve:{}:{}:{}:{}".format(c.from_user.id, bid, final_price, promo)))

    bot.send_message(
        ADMIN_ID,
        "🛒 <b>Новая покупка</b>\n\nID: <code>{}</code>\nСборка: <b>{}</b>\nЦена: <b>{}₽</b>\nПромокод: <b>{}</b>".format(c.from_user.id, b[1], final_price, promo_text),
        reply_markup=kb
    )

    bot.send_message(c.from_user.id, "✅ Заявка отправлена админу.\n\n💰 Цена: <b>{}₽</b>".format(final_price))
@bot.callback_query_handler(func=lambda c: c.data.startswith("approve:"))
def approve(c):
    if not is_admin(c.from_user.id):
        return
    _, uid, bid, price, promo = c.data.split(":")
    uid = int(uid)
    bid = int(bid)
    price = int(price)
    b = get_build(bid)
    if not b:
        return

    con = db()
    cur = con.cursor()
    cur.execute("INSERT INTO purchases(user_id,build_id,price,promo,created_at) VALUES(?,?,?,?,?)", (uid, bid, price, promo, int(time.time())))
    cur.execute("UPDATE builds SET sales=sales+1 WHERE id=?", (bid,))
    if promo != "none":
        cur.execute("UPDATE promo SET uses_left=uses_left-1 WHERE code=?", (promo,))
    con.commit()
    con.close()

    send_file_or_link(uid, "✅ Покупка подтверждена!\n\n{}".format(b[1]), b[4])
    bot.send_message(c.from_user.id, "✅ Выдано.")

@bot.callback_query_handler(func=lambda c: c.data.startswith("promoask:"))
def promoask(c):
    bid = int(c.data.split(":")[1])
    temp[c.from_user.id] = {"promo_buy_build": bid}
    steps[c.from_user.id] = "promo_buy_input"
    bot.send_message(c.from_user.id, "🎟 Введи промокод для этой сборки:", reply_markup=back_reply())

@bot.message_handler(func=lambda m: steps.get(m.chat.id) == "promo_buy_input")
def promo_buy_input(m):
    if m.text == "⬅️ Назад":
        steps.pop(m.chat.id, None)
        temp.pop(m.chat.id, None)
        back(m)
        return

    code = m.text.strip().upper()
    bid = temp[m.chat.id]["promo_buy_build"]

    con = db()
    cur = con.cursor()

    cur.execute("SELECT id,name,price FROM builds WHERE id=? AND is_free=0", (bid,))
    build = cur.fetchone()

    if not build:
        con.close()
        bot.send_message(m.chat.id, "❌ Платная сборка не найдена.", reply_markup=main_menu())
        return

    cur.execute("SELECT code,discount,uses_left,promo_type,build_id FROM promo WHERE code=? AND uses_left>0", (code,))
    p = cur.fetchone()
    con.close()

    if not p:
        bot.send_message(m.chat.id, "❌ Промокод не найден или закончился.")
        return

    if p[3] == "build" and int(p[4]) != int(bid):
        bot.send_message(m.chat.id, "❌ Этот промокод не подходит для этой сборки.")
        return

    old_price = int(build[2])
    discount = int(p[1])

    if p[3] == "build":
        new_price = 0
    else:
        new_price = max(0, old_price - int(old_price * discount / 100))

    kb = types.InlineKeyboardMarkup()
    kb.add(types.InlineKeyboardButton("✅ Купить со скидкой", callback_data="buy:{}:{}".format(bid, code)))
    kb.add(types.InlineKeyboardButton("⬅️ Вернуться назад", callback_data="back_main"))

    bot.send_message(
        m.chat.id,
        "✅ Промокод применён!\n\n📦 Сборка: <b>{}</b>\n💰 Было: <b>{}₽</b>\n🎟 Скидка: <b>{}%</b>\n✅ Теперь: <b>{}₽</b>".format(build[1], old_price, discount, new_price),
        reply_markup=kb
    )

    steps.pop(m.chat.id, None)
    temp.pop(m.chat.id, None)
@bot.callback_query_handler(func=lambda c: c.data.startswith("reviews:"))
def reviews(c):
    bid = c.data.split(":")[1]
    con = db()
    cur = con.cursor()
    cur.execute("SELECT text FROM reviews WHERE build_id=? ORDER BY id DESC LIMIT 10", (bid,))
    rows = cur.fetchall()
    con.close()
    if not rows:
        bot.send_message(c.from_user.id, "⭐ Отзывов пока нет.")
        return
    text = "⭐ <b>Отзывы:</b>\n\n"
    for r in rows:
        text += "• {}\n\n".format(r[0])
    bot.send_message(c.from_user.id, text)


@bot.callback_query_handler(func=lambda c: c.data == "admin_list")
def admin_list(c):
    if not is_admin(c.from_user.id):
        return

    con = db()
    cur = con.cursor()

    text = "👑 <b>Админы Gladiator Bot</b>\n\n"

    text += "🛡 <b>Владельцы:</b>\n"
    text += "• Главный владелец: <code>{}</code>\n".format(ADMIN_ID)

    cur.execute("SELECT user_id FROM owners")
    owners = cur.fetchall()

    for o in owners:
        uid = o[0]
        try:
            user = bot.get_chat(uid)
            username = "@" + user.username if user.username else "Без username"
            name = user.first_name or "Без имени"
            text += "• {} — <code>{}</code> {}\n".format(name, uid, username)
        except:
            text += "• <code>{}</code>\n".format(uid)

    text += "\n⚙️ <b>Администраторы:</b>\n"

    cur.execute("SELECT user_id FROM admins WHERE user_id NOT IN (SELECT user_id FROM owners)")
    admins = cur.fetchall()
    con.close()

    if not admins:
        text += "Администраторов пока нет.\n"
    else:
        for a in admins:
            uid = a[0]
            try:
                user = bot.get_chat(uid)
                username = "@" + user.username if user.username else "Без username"
                name = user.first_name or "Без имени"
                text += "• {} — <code>{}</code> {}\n".format(name, uid, username)
            except:
                text += "• <code>{}</code>\n".format(uid)

    bot.send_message(c.from_user.id, text)

@bot.callback_query_handler(func=lambda c: c.data == "admin_list")
def admin_list(c):
    if not is_admin(c.from_user.id):
        return

    con = db()
    cur = con.cursor()

    text = "👑 <b>Админы Gladiator Bot</b>\n\n"

    text += "🛡 <b>Владельцы:</b>\n"
    text += "• Главный владелец: <code>{}</code>\n".format(ADMIN_ID)

    cur.execute("SELECT user_id FROM owners")
    owners = cur.fetchall()

    for o in owners:
        uid = o[0]
        try:
            user = bot.get_chat(uid)
            username = "@" + user.username if user.username else "Без username"
            name = user.first_name or "Без имени"
            text += "• {} — <code>{}</code> {}\n".format(name, uid, username)
        except:
            text += "• <code>{}</code>\n".format(uid)

    text += "\n⚙️ <b>Администраторы:</b>\n"

    cur.execute("SELECT user_id FROM admins WHERE user_id NOT IN (SELECT user_id FROM owners)")
    admins = cur.fetchall()
    con.close()

    if not admins:
        text += "Администраторов пока нет.\n"
    else:
        for a in admins:
            uid = a[0]
            try:
                user = bot.get_chat(uid)
                username = "@" + user.username if user.username else "Без username"
                name = user.first_name or "Без имени"
                text += "• {} — <code>{}</code> {}\n".format(name, uid, username)
            except:
                text += "• <code>{}</code>\n".format(uid)

    bot.send_message(c.from_user.id, text)

def resolve_user_id(raw):
    raw = raw.strip()
    if raw.startswith("@"):
        try:
            u = bot.get_chat(raw)
            return int(u.id)
        except:
            return None
    try:
        return int(raw)
    except:
        return None

@bot.message_handler(commands=["addadmin"])
def cmd_addadmin(m):
    if not is_owner(m.chat.id):
        bot.send_message(m.chat.id, "❌ Только владелец может выдавать админку.")
        return

    parts = m.text.split(maxsplit=1)
    if len(parts) < 2:
        bot.send_message(m.chat.id, "❌ Пример: <code>/addadmin 123456789</code>")
        return

    uid = resolve_user_id(parts[1])
    if not uid:
        bot.send_message(m.chat.id, "❌ Не смог найти пользователя. Лучше укажи его ID.")
        return

    con = db()
    cur = con.cursor()
    cur.execute("INSERT OR IGNORE INTO admins(user_id) VALUES(?)", (uid,))
    con.commit()
    con.close()

    bot.send_message(m.chat.id, "✅ Админ добавлен: <code>{}</code>".format(uid))
    try:
        bot.send_message(uid, "⚙️ Тебе выдали доступ администратора Gladiator Bot.")
    except:
        pass

@bot.message_handler(commands=["deladmin"])
def cmd_deladmin(m):
    if not is_owner(m.chat.id):
        bot.send_message(m.chat.id, "❌ Только владелец может снимать админку.")
        return

    parts = m.text.split(maxsplit=1)
    if len(parts) < 2:
        bot.send_message(m.chat.id, "❌ Пример: <code>/deladmin 123456789</code>")
        return

    uid = resolve_user_id(parts[1])
    if not uid:
        bot.send_message(m.chat.id, "❌ Не смог найти пользователя. Лучше укажи его ID.")
        return

    con = db()
    cur = con.cursor()
    cur.execute("DELETE FROM admins WHERE user_id=?", (uid,))
    con.commit()
    con.close()

    bot.send_message(m.chat.id, "✅ Админка снята: <code>{}</code>".format(uid))

@bot.message_handler(commands=["addowner"])
def cmd_addowner(m):
    if m.chat.id != ADMIN_ID:
        bot.send_message(m.chat.id, "❌ Только главный владелец может выдавать owner.")
        return

    parts = m.text.split(maxsplit=1)
    if len(parts) < 2:
        bot.send_message(m.chat.id, "❌ Пример: <code>/addowner 123456789</code>")
        return

    uid = resolve_user_id(parts[1])
    if not uid:
        bot.send_message(m.chat.id, "❌ Не смог найти пользователя. Лучше укажи его ID.")
        return

    con = db()
    cur = con.cursor()
    cur.execute("INSERT OR IGNORE INTO owners(user_id) VALUES(?)", (uid,))
    cur.execute("DELETE FROM admins WHERE user_id=?", (uid,))
    con.commit()
    con.close()

    bot.send_message(m.chat.id, "✅ Owner добавлен: <code>{}</code>".format(uid))
    try:
        bot.send_message(uid, "👑 Тебе выдали OWNER доступ Gladiator Bot.")
    except:
        pass

@bot.message_handler(commands=["delowner"])
def cmd_delowner(m):
    if m.chat.id != ADMIN_ID:
        bot.send_message(m.chat.id, "❌ Только главный владелец может снимать owner.")
        return

    parts = m.text.split(maxsplit=1)
    if len(parts) < 2:
        bot.send_message(m.chat.id, "❌ Пример: <code>/delowner 123456789</code>")
        return

    uid = resolve_user_id(parts[1])
    if not uid:
        bot.send_message(m.chat.id, "❌ Не смог найти пользователя. Лучше укажи его ID.")
        return

    if uid == ADMIN_ID:
        bot.send_message(m.chat.id, "❌ Главного владельца снять нельзя.")
        return

    con = db()
    cur = con.cursor()
    cur.execute("DELETE FROM owners WHERE user_id=?", (uid,))
    con.commit()
    con.close()

    bot.send_message(m.chat.id, "✅ Owner снят: <code>{}</code>".format(uid))

@bot.message_handler(commands=["admins"])
def cmd_admins(m):
    if not is_admin(m.chat.id):
        return

    con = db()
    cur = con.cursor()

    text = "👑 <b>Владельцы:</b>\n"
    text += "• Главный владелец: <code>{}</code>\n".format(ADMIN_ID)

    cur.execute("SELECT user_id FROM owners")
    owners = cur.fetchall()

    for o in owners:
        uid = o[0]
        try:
            u = bot.get_chat(uid)
            username = "@" + u.username if u.username else "Без username"
            name = u.first_name or "Без имени"
            text += "• {} — <code>{}</code> {}\n".format(name, uid, username)
        except:
            text += "• <code>{}</code>\n".format(uid)

    text += "\n⚙️ <b>Администраторы:</b>\n"

    cur.execute("SELECT user_id FROM admins WHERE user_id NOT IN (SELECT user_id FROM owners)")
    admins = cur.fetchall()
    con.close()

    if not admins:
        text += "Админов пока нет."
    else:
        for a in admins:
            uid = a[0]
            try:
                u = bot.get_chat(uid)
                username = "@" + u.username if u.username else "Без username"
                name = u.first_name or "Без имени"
                text += "• {} — <code>{}</code> {}\n".format(name, uid, username)
            except:
                text += "• <code>{}</code>\n".format(uid)

    bot.send_message(m.chat.id, text)

@bot.message_handler(commands=["fixadmins"])
def fix_admins(m):
    if m.chat.id != ADMIN_ID:
        return

    con = db()
    cur = con.cursor()
    cur.execute("DELETE FROM admins WHERE user_id IN (SELECT user_id FROM owners)")
    con.commit()
    con.close()

    bot.send_message(m.chat.id, "✅ Дубли owner/admin очищены.")

@bot.callback_query_handler(func=lambda c: c.data.startswith("support_reply:"))
def support_reply_start(c):
    if not is_admin(c.from_user.id):
        return

    request_id = int(c.data.split(":")[1])

    con = db()
    cur = con.cursor()
    cur.execute("SELECT user_id, username, message FROM support_requests WHERE id=?", (request_id,))
    req = cur.fetchone()
    con.close()

    if not req:
        bot.send_message(c.from_user.id, "❌ Запрос не найден.")
        return

    temp[c.from_user.id] = {
        "support_request_id": request_id,
        "support_user_id": req[0]
    }

    steps[c.from_user.id] = "support_answer"

    bot.send_message(
        c.from_user.id,
        "✉️ <b>Ответ на запрос #{}</b>\n\n👤 Пользователь: {}\n\nНапиши ответ:".format(request_id, req[1]),
        reply_markup=back_reply()
    )

@bot.message_handler(func=lambda m: steps.get(m.chat.id) == "support_answer")
def support_reply_finish(m):
    if m.text == "⬅️ Назад":
        steps.pop(m.chat.id, None)
        temp.pop(m.chat.id, None)
        back(m)
        return

    data = temp.get(m.chat.id)
    if not data:
        bot.send_message(m.chat.id, "❌ Ошибка. Попробуй заново.")
        return

    user_id = data["support_user_id"]
    request_id = data["support_request_id"]

    reply_kb = types.InlineKeyboardMarkup()
    reply_kb.add(types.InlineKeyboardButton("💬 Ответить", callback_data="support_user_reply:{}".format(request_id)))

    bot.send_message(
        user_id,
        "🛠 <b>Ответ тех поддержки</b>\n\n📩 По запросу #<b>{}</b>\n\n💬 {}".format(request_id, m.text),
        reply_markup=reply_kb
    )

    con = db()
    cur = con.cursor()
    cur.execute(
        "INSERT INTO support_messages(request_id,sender_id,sender_role,message,created_at) VALUES(?,?,?,?,?)",
        (request_id, m.chat.id, "admin", m.text, int(time.time()))
    )
    con.commit()
    con.close()

    bot.send_message(m.chat.id, "✅ Ответ отправлен пользователю.", reply_markup=main_menu())

    steps.pop(m.chat.id, None)
    temp.pop(m.chat.id, None)

@bot.callback_query_handler(func=lambda c: c.data.startswith("support_close:"))
def support_close(c):
    if not is_admin(c.from_user.id):
        return

    request_id = int(c.data.split(":")[1])

    con = db()
    cur = con.cursor()
    cur.execute("SELECT user_id FROM support_requests WHERE id=?", (request_id,))
    req = cur.fetchone()

    if not req:
        con.close()
        bot.send_message(c.from_user.id, "❌ Запрос не найден.")
        return

    cur.execute("UPDATE support_requests SET status='closed' WHERE id=?", (request_id,))
    con.commit()
    con.close()

    bot.send_message(c.from_user.id, "✅ Запрос #{} закрыт.".format(request_id))

    try:
        bot.send_message(req[0], "✅ <b>Ваш запрос #{} закрыт администрацией.</b>".format(request_id), reply_markup=main_menu())
    except:
        pass

@bot.callback_query_handler(func=lambda c: c.data.startswith("support_user_reply:"))
def support_user_reply_start(c):
    request_id = int(c.data.split(":")[1])

    con = db()
    cur = con.cursor()
    cur.execute("SELECT status FROM support_requests WHERE id=? AND user_id=?", (request_id, c.from_user.id))
    req = cur.fetchone()
    con.close()

    if not req:
        bot.send_message(c.from_user.id, "❌ Запрос не найден.")
        return

    if req[0] == "closed":
        bot.send_message(c.from_user.id, "❌ Этот запрос уже закрыт.")
        return

    temp[c.from_user.id] = {"support_user_reply_id": request_id}
    steps[c.from_user.id] = "support_user_answer"

    bot.send_message(c.from_user.id, "💬 Напиши сообщение в поддержку по запросу #{}:".format(request_id), reply_markup=back_reply())

@bot.message_handler(func=lambda m: steps.get(m.chat.id) == "support_user_answer")
def support_user_reply_finish(m):
    if m.text == "⬅️ Назад":
        steps.pop(m.chat.id, None)
        temp.pop(m.chat.id, None)
        back(m)
        return

    request_id = temp[m.chat.id]["support_user_reply_id"]
    username = "@" + m.from_user.username if m.from_user.username else "Не указан"

    con = db()
    cur = con.cursor()
    cur.execute("SELECT status FROM support_requests WHERE id=? AND user_id=?", (request_id, m.chat.id))
    req = cur.fetchone()
    con.close()

    if not req or req[0] == "closed":
        bot.send_message(m.chat.id, "❌ Запрос закрыт или не найден.", reply_markup=main_menu())
        return

    con = db()
    cur = con.cursor()
    cur.execute(
        "INSERT INTO support_messages(request_id,sender_id,sender_role,message,created_at) VALUES(?,?,?,?,?)",
        (request_id, m.chat.id, "user", m.text, int(time.time()))
    )
    con.commit()
    con.close()

    text = (
        "🛠 <b>Ответ пользователя</b>\n\n"
        "📩 Запрос #<b>{}</b>\n\n"
        "🆔ID: <code>{}</code>\n"
        "👤Username: {}\n\n"
        "💬Сообщение:\n\n{}"
    ).format(request_id, m.chat.id, username, m.text)

    kb = types.InlineKeyboardMarkup()
    kb.add(types.InlineKeyboardButton("✉️ Ответить", callback_data="support_reply:{}".format(request_id)))
    kb.add(types.InlineKeyboardButton("✅ Закрыть запрос", callback_data="support_close:{}".format(request_id)))

    for staff_id in get_support_staff_ids():
        try:
            bot.send_message(staff_id, text, reply_markup=kb)
        except:
            pass

    bot.send_message(m.chat.id, "✅ Сообщение отправлено в поддержку.", reply_markup=main_menu())

    steps.pop(m.chat.id, None)
    temp.pop(m.chat.id, None)

@bot.callback_query_handler(func=lambda c: c.data == "support_history")
def support_history(c):
    if not is_admin(c.from_user.id):
        return

    con = db()
    cur = con.cursor()
    cur.execute("""
        SELECT id,user_id,username,message,created_at,status
        FROM support_requests
        ORDER BY id DESC
        LIMIT 20
    """)
    rows = cur.fetchall()
    con.close()

    if not rows:
        bot.send_message(c.from_user.id, "📜 Истории запросов пока нет.")
        return

    text = "📜 <b>История запросов</b>\n\n"

    for r in rows:
        date = time.strftime("%d.%m.%Y %H:%M", time.localtime(r[4]))
        status = "✅ закрыт" if r[5] == "closed" else "🟢 открыт"
        msg = r[3]
        if len(msg) > 60:
            msg = msg[:60] + "..."

        text += (
            "📩 <b>Запрос #{}</b> — {}\n"
            "👤 {} | <code>{}</code>\n"
            "🕒 {}\n"
            "💬 {}\n"
            "━━━━━━━━━━━━━━\n"
        ).format(r[0], status, r[2], r[1], date, msg)

    kb = types.InlineKeyboardMarkup()
    kb.add(types.InlineKeyboardButton("🔍 Посмотреть запрос", callback_data="support_view_ask"))
    bot.send_message(c.from_user.id, text[:3900], reply_markup=kb)

@bot.callback_query_handler(func=lambda c: c.data == "support_view_ask")
def support_view_ask(c):
    if not is_admin(c.from_user.id):
        return
    steps[c.from_user.id] = "support_view_id"
    bot.send_message(c.from_user.id, "🔍 Введи номер запроса, например: <code>2</code>", reply_markup=back_reply())

@bot.message_handler(func=lambda m: steps.get(m.chat.id) == "support_view_id")
def support_view_id(m):
    if m.text == "⬅️ Назад":
        steps.pop(m.chat.id, None)
        back(m)
        return

    try:
        request_id = int(m.text)
    except:
        bot.send_message(m.chat.id, "❌ Введи номер запроса числом.")
        return

    con = db()
    cur = con.cursor()

    cur.execute("SELECT user_id,username,status,created_at FROM support_requests WHERE id=?", (request_id,))
    req = cur.fetchone()

    if not req:
        con.close()
        bot.send_message(m.chat.id, "❌ Запрос не найден.")
        return

    cur.execute("""
        SELECT sender_id,sender_role,message,created_at
        FROM support_messages
        WHERE request_id=?
        ORDER BY id ASC
    """, (request_id,))
    msgs = cur.fetchall()
    con.close()

    status = "✅ закрыт" if req[2] == "closed" else "🟢 открыт"
    text = "📩 <b>Запрос #{}</b> — {}\n👤 {} | <code>{}</code>\n\n".format(request_id, status, req[1], req[0])

    for msg in msgs:
        role = "👤 Пользователь" if msg[1] == "user" else "⚙️ Админ"
        date = time.strftime("%d.%m.%Y %H:%M", time.localtime(msg[3]))
        text += "{} | <code>{}</code>\n🕒 {}\n💬 {}\n\n".format(role, msg[0], date, msg[2])

    bot.send_message(m.chat.id, text[:3900], reply_markup=main_menu())
    steps.pop(m.chat.id, None)

@bot.message_handler(commands=["closedzapros"])
def closed_zapros(m):
    if not is_admin(m.chat.id):
        return

    parts = m.text.split(maxsplit=1)

    if len(parts) < 2:
        bot.send_message(m.chat.id, "❌ Пример: <code>/closedzapros 2</code>")
        return

    try:
        request_id = int(parts[1])
    except:
        bot.send_message(m.chat.id, "❌ Номер запроса должен быть числом.")
        return

    con = db()
    cur = con.cursor()

    cur.execute("SELECT user_id,status FROM support_requests WHERE id=?", (request_id,))
    req = cur.fetchone()

    if not req:
        con.close()
        bot.send_message(m.chat.id, "❌ Запрос не найден.")
        return

    if req[1] == "closed":
        con.close()
        bot.send_message(m.chat.id, "❌ Запрос уже закрыт.")
        return

    cur.execute("UPDATE support_requests SET status='closed' WHERE id=?", (request_id,))
    con.commit()
    con.close()

    bot.send_message(m.chat.id, "✅ Запрос #{} закрыт.".format(request_id))

    try:
        bot.send_message(
            req[0],
            "✅ <b>Ваш запрос #{} был закрыт администрацией.</b>".format(request_id),
            reply_markup=main_menu()
        )
    except:
        pass

@bot.callback_query_handler(func=lambda c: c.data == "admin_commands")
def admin_commands(c):
    if not is_admin(c.from_user.id):
        return

    text = """
📖 <b>Команды админа Gladiator Bot</b>

👑 <b>Владельцы:</b>
<code>/addowner ID</code> — выдать владельца.
<code>/delowner ID</code> — снять владельца.
<code>/addadmin ID</code> — выдать админку.
<code>/deladmin ID</code> — снять админку.
<code>/admins</code> — список владельцев и админов.

🛠 <b>Поддержка:</b>
<code>/closedzapros НОМЕР</code> — закрыть запрос.
Пример: <code>/closedzapros 2</code>

⚙️ <b>Панель:</b>
Через кнопку <b>Панель администратора</b> можно:
• добавлять платные/бесплатные сборки;
• добавлять файлы, ссылки и скриншоты;
• смотреть пользователей;
• создавать промокоды;
• делать сборку хитом;
• смотреть историю запросов.

🎟 <b>Как создать промокоды:</b>

💸 <b>Промокод на скидку:</b>
<code>TEXT ПРОЦЕНТ КОЛ-ВО</code>

Пример:
<code>GLADIATOR10 10 50</code>

Это значит:
• GLADIATOR10 — текст промокода;
• 10 — процент скидки;
• 50 — количество активаций.

Если сборка стоит 500₽, а промо даёт 10%, бот сам сделает цену 450₽.

📦 <b>Промокод на платную сборку:</b>
<code>TEXT ID_СБОРКИ КОЛ-ВО</code>

Пример:
<code>GLADIATOR67 3 50</code>
"""

    bot.send_message(c.from_user.id, text)
print("Gladiator Bot started...")
bot.infinity_polling(skip_pending=True)














