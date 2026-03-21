import asyncio
import random
import time
import sqlite3
from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import Command, CommandObject
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

# --- НАСТРОЙКИ ---
API_TOKEN = '8751988721:AAGQnSsHfCC2GQwPfy_st-MVtfssG8Zecso'
COOLDOWN_LOOT = 10 * 60
COOLDOWN_BONUS = 24 * 3600
WORKER_PRICE = 1000  
WORKER_PROFIT = 100  

bot = Bot(token=API_TOKEN)
dp = Dispatcher()

# --- СОСТОЯНИЯ (FSM) ---
class HireState(StatesGroup):
    waiting_for_amount = State()

# --- СПИСОК ПОДАРКОВ И КОМПЛИМЕНТОВ ---
GIFTS = {
    "1": {"price": 699, "profit": 50, "emoji": "📱", "name": "Айфон"},
    "2": {"price": 300, "profit": 20, "emoji": "💻", "name": "МакБук"},
    "3": {"price": 250, "profit": 15, "emoji": "💻", "name": "Ноутбук"},
    "4": {"price": 500, "profit": 35, "emoji": "🖥", "name": "Игровой Компьютер"},
    "5": {"price": 1100, "profit": 100, "emoji": "🚗", "name": "Автомобиль"},
    "6": {"price": 2000, "profit": 200, "emoji": "💍", "name": "Кольцо с бриллиантом"},
    "7": {"price": 5000, "profit": 400, "emoji": "🛥", "name": "Яхта"}
}

COMPLIMENTS = [
    "Ты выглядишь потрясающе! 😍", "У тебя прекрасная улыбка! ✨", "С тобой так тепло и уютно. 🌸",
    "Твои глаза просто космос! 🌌", "Ты невероятно умный(ая) и интересный(ая) собеседник! 🧠",
    "Твоя энергия заряжает позитивом! ⚡️", "Ты делаешь этот мир лучше одним своим присутствием. 🌍",
    "У тебя безупречный вкус! 👗👔", "Ты просто золото! 🏆", "Каждое мгновение с тобой — праздник! 🎉"
]

# --- БАЗА ДАННЫХ ---
def init_db():
    conn = sqlite3.connect('loot.db'); cur = conn.cursor()
    cur.execute('''CREATE TABLE IF NOT EXISTS users 
                  (id INTEGER PRIMARY KEY, name TEXT, username TEXT, exp INTEGER DEFAULT 0, 
                   last_loot INTEGER DEFAULT 0, last_bonus INTEGER DEFAULT 0,
                   workers INTEGER DEFAULT 0, last_collect INTEGER DEFAULT 0, partner_id INTEGER DEFAULT 0)''')
    try: cur.execute("ALTER TABLE users ADD COLUMN partner_id INTEGER DEFAULT 0")
    except: pass
    cur.execute('''CREATE TABLE IF NOT EXISTS inventory (user_id INTEGER, item TEXT, amount INTEGER DEFAULT 0)''')
    conn.commit(); conn.close()

def get_user(user: types.User):
    conn = sqlite3.connect('loot.db'); cur = conn.cursor()
    cur.execute("SELECT exp, last_loot, last_bonus, workers, last_collect, partner_id, name, username FROM users WHERE id = ?", (user.id,))
    res = cur.fetchone(); uname = user.username.lower() if user.username else ""
    if not res:
        now = int(time.time())
        cur.execute("INSERT INTO users (id, name, username, exp, last_collect) VALUES (?, ?, ?, 0, ?)", (user.id, user.first_name, uname, now))
        conn.commit(); res = (0, 0, 0, 0, now, 0, user.first_name, uname)
    elif res[7] != uname:
        cur.execute("UPDATE users SET username = ? WHERE id = ?", (uname, user.id)); conn.commit()
    conn.close(); return res

def get_user_by_id(uid):
    conn = sqlite3.connect('loot.db'); cur = conn.cursor()
    cur.execute("SELECT name, username FROM users WHERE id = ?", (uid,)); res = cur.fetchone(); conn.close()
    return res if res else ("Неизвестный", "")

def get_user_id_by_username(username):
    conn = sqlite3.connect('loot.db'); cur = conn.cursor()
    cur.execute("SELECT id, name FROM users WHERE username = ?", (username.replace('@', '').lower(),))
    res = cur.fetchone(); conn.close(); return res

def get_inventory_profit(user_id):
    conn = sqlite3.connect('loot.db'); cur = conn.cursor()
    cur.execute("SELECT item, amount FROM inventory WHERE user_id = ?", (user_id,))
    rows = cur.fetchall(); conn.close(); total_profit, items_list = 0, []
    for item, amount in rows:
        if item in GIFTS:
            total_profit += GIFTS[item]['profit'] * amount
            items_list.append(f"{GIFTS[item]['emoji']} {GIFTS[item]['name']} (x{amount})")
    return total_profit, items_list

def give_item(sender_id, receiver_id, price, item_id):
    conn = sqlite3.connect('loot.db'); cur = conn.cursor()
    cur.execute("UPDATE users SET exp = exp - ? WHERE id = ?", (price, sender_id))
    cur.execute("SELECT amount FROM inventory WHERE user_id = ? AND item = ?", (receiver_id, item_id))
    if cur.fetchone(): cur.execute("UPDATE inventory SET amount = amount + 1 WHERE user_id = ? AND item = ?", (receiver_id, item_id))
    else: cur.execute("INSERT INTO inventory (user_id, item, amount) VALUES (?, ?, 1)", (receiver_id, item_id))
    conn.commit(); conn.close()

# --- ОСНОВНЫЕ КОМАНДЫ ---
@dp.message(Command("start"))
async def cmd_start(m: types.Message, command: CommandObject):
    u = get_user(m.from_user)
    if command.args and command.args.isdigit() and int(command.args) != m.from_user.id:
        if u[0] == 0:
            conn = sqlite3.connect('loot.db'); cur = conn.cursor()
            cur.execute("UPDATE users SET exp = exp + 500 WHERE id = ?", (int(command.args),))
            cur.execute("UPDATE users SET exp = exp + 200 WHERE id = ?", (m.from_user.id,))
            conn.commit(); conn.close()
            try: await bot.send_message(int(command.args), "💎 Друг пришел по ссылке! <b>+500$</b>", parse_mode="HTML")
            except: pass
    await m.reply(f"<b>Привет, {m.from_user.first_name}!</b> 👋", parse_mode="HTML")

@dp.message(Command("profile"))
async def cmd_profile(m: types.Message):
    u = get_user(m.from_user); status = "Одинок(а) 💨"
    if u[5] != 0:
        p_name, _ = get_user_by_id(u[5]); status = f"В браке с <b>{p_name}</b> ❤️"
    _, items_list = get_inventory_profit(m.from_user.id); inv_text = "\n".join(items_list) if items_list else "Пусто"
    text = (f"👤 <b>Профиль: {m.from_user.first_name}</b>\n🆔 ID: <code>{m.from_user.id}</code>\n💍 Статус: {status}\n\n"
            f"💵 Баланс: <b>{u[0]} $</b>\n👷 Рабочих: <b>{u[3]}</b>\n\n🎒 <b>Инвентарь:</b>\n{inv_text}")
    await m.reply(text, parse_mode="HTML")

# --- БРАК ---
@dp.message(Command("marry"))
async def cmd_marry(m: types.Message):
    if not m.reply_to_message: return await m.reply("Ответь на сообщение партнера! 💍")
    u, t = get_user(m.from_user), get_user(m.reply_to_message.from_user)
    if u[5] or t[5]: return await m.reply("Кто-то уже в браке! 💔")
    kb = InlineKeyboardBuilder()
    kb.button(text="Да ❤️", callback_data=f"ma_y_{m.reply_to_message.from_user.id}_{m.from_user.id}")
    kb.button(text="Нет 💔", callback_data=f"ma_n_{m.reply_to_message.from_user.id}_{m.from_user.id}")
    await m.reply(f"💍 <b>{m.reply_to_message.from_user.first_name}</b>, согласны?", reply_markup=kb.as_markup(), parse_mode="HTML")

@dp.callback_query(F.data.startswith("ma_"))
async def marry_cb(c: types.CallbackQuery):
    _, act, tid, pid = c.data.split("_")
    if c.from_user.id != int(tid): return await c.answer("Не тебе!", show_alert=True)
    if act == "y":
        conn = sqlite3.connect('loot.db'); cur = conn.cursor()
        cur.execute("UPDATE users SET partner_id = ? WHERE id = ?", (tid, pid)); cur.execute("UPDATE users SET partner_id = ? WHERE id = ?", (pid, tid))
        conn.commit(); conn.close(); await c.message.edit_text("🥳 <b>ГОРЬКО!</b> 💍", parse_mode="HTML")
    else: await c.message.edit_text("💔 Отказ.")

@dp.message(Command("divorce"))
async def divorce(m: types.Message):
    u = get_user(m.from_user)
    if not u[5]: return await m.reply("Ты не в браке!")
    conn = sqlite3.connect('loot.db'); cur = conn.cursor()
    cur.execute("UPDATE users SET partner_id = 0 WHERE id = ?", (m.from_user.id,)); cur.execute("UPDATE users SET partner_id = 0 WHERE id = ?", (u[5],))
    conn.commit(); conn.close(); await m.reply("💔 Развод оформлен.")

# --- ЭКОНОМИКА ---
@dp.message(Command("loot"))
async def cmd_loot(m: types.Message):
    u = get_user(m.from_user); now = int(time.time())
    if now - u[1] < COOLDOWN_LOOT: return await m.reply("⏳ Рано!")
    win = random.randint(50, 200)
    conn = sqlite3.connect('loot.db'); cur = conn.cursor()
    cur.execute("UPDATE users SET exp = exp + ?, last_loot = ? WHERE id = ?", (win, now, m.from_user.id))
    conn.commit(); conn.close(); await m.reply(f"📦 Кейс: <b>+{win}$</b>", parse_mode="HTML")

@dp.message(Command("business", "bussines"))
async def business(m: types.Message):
    u = get_user(m.from_user); gift_profit, _ = get_inventory_profit(m.from_user.id)
    gp = min(400, gift_profit)
    await m.reply(f"🏢 <b>Бизнес</b>\n👷 Рабочих: {u[3]} ({u[3]*WORKER_PROFIT}$/ч)\n🎁 Подарки: {gp}$/ч\n💰 <b>Итого: {(u[3]*WORKER_PROFIT)+gp}$/ч</b>", parse_mode="HTML")

@dp.message(Command("hire"))
async def hire_start(m: types.Message, command: CommandObject, state: FSMContext):
    u = get_user(m.from_user); max_w = u[0] // WORKER_PRICE
    if command.args and command.args.isdigit():
        amt = int(command.args)
        if amt <= 0 or u[0] < amt * WORKER_PRICE: return await m.reply("❌ Ошибка суммы!")
        conn = sqlite3.connect('loot.db'); cur = conn.cursor()
        cur.execute("UPDATE users SET exp = exp - ?, workers = workers + ? WHERE id = ?", (amt*WORKER_PRICE, amt, m.from_user.id))
        conn.commit(); conn.close(); return await m.reply(f"✅ Нанято {amt} рабочих!")
    if max_w < 1: return await m.reply(f"❌ Нужно {WORKER_PRICE}$.")
    await m.reply(f"👷 Баланс: {u[0]}$ (Доступно: {max_w})\nВведи количество или 'отмена':"); await state.set_state(HireState.waiting_for_amount)

@dp.message(HireState.waiting_for_amount)
async def hire_proc(m: types.Message, state: FSMContext):
    if m.text.lower() == 'отмена': await state.clear(); return await m.reply("❌ Отмена.")
    if not m.text.isdigit(): return await m.reply("❌ Введи число!")
    amt = int(m.text); u = get_user(m.from_user); price = amt * WORKER_PRICE
    if amt <= 0 or u[0] < price: return await m.reply("❌ Недостаточно средств!")
    conn = sqlite3.connect('loot.db'); cur = conn.cursor()
    cur.execute("UPDATE users SET exp = exp - ?, workers = workers + ? WHERE id = ?", (price, amt, m.from_user.id))
    conn.commit(); conn.close(); await state.clear(); await m.reply(f"✅ Нанято {amt} рабочих!")

@dp.message(Command("collect"))
async def collect(m: types.Message):
    u = get_user(m.from_user); now = int(time.time()); hrs = (now - u[4]) // 3600
    if hrs < 1: return await m.reply("⏳ Копим минимум час!")
    gp, _ = get_inventory_profit(m.from_user.id)
    p = (hrs * u[3] * WORKER_PROFIT) + (hrs * min(400, gp))
    conn = sqlite3.connect('loot.db'); cur = conn.cursor()
    cur.execute("UPDATE users SET exp = exp + ?, last_collect = ? WHERE id = ?", (p, now, m.from_user.id))
    conn.commit(); conn.close(); await m.reply(f"📥 Собрано: <b>{p}$</b>", parse_mode="HTML")

@dp.message(Command("pay"))
async def pay(m: types.Message, command: CommandObject):
    if not command.args or len(command.args.split()) < 2: return await m.reply("Пример: /pay @user 100")
    un, amt = command.args.split()[0].replace('@', '').lower(), int(command.args.split()[1])
    u = get_user(m.from_user)
    if u[0] < amt or amt <= 0: return await m.reply("❌ Ошибка!")
    t = get_user_id_by_username(un)
    if not t: return await m.reply("Не найден!")
    conn = sqlite3.connect('loot.db'); cur = conn.cursor()
    cur.execute("UPDATE users SET exp = exp - ? WHERE id = ?", (amt, m.from_user.id)); cur.execute("UPDATE users SET exp = exp + ? WHERE id = ?", (amt, t[0]))
    conn.commit(); conn.close(); await m.reply(f"✅ Переведено {amt}$ для @{un}")

# --- ПОДАРКИ ---
@dp.message(Command("gift"))
async def cmd_gift(m: types.Message, command: CommandObject):
    if not command.args:
        txt = "🎁 <b>Магазин:</b>\n"
        for k, v in GIFTS.items(): txt += f"<code>{k}</code>. {v['emoji']} {v['name']} — {v['price']}$\n"
        return await m.reply(txt, parse_mode="HTML")
    args = command.args.split(" ", 1)
    if m.reply_to_message: tid, tname, item_id = m.reply_to_message.from_user.id, m.reply_to_message.from_user.first_name, command.args.strip()
    else:
        if len(args) < 2 or not args[0].startswith("@"): return await m.reply("Укажи @юзер и ID!")
        td = get_user_id_by_username(args[0])
        if not td: return await m.reply("Нет в БД!"); tid, tname, item_id = td[0], td[1], args[1].strip()
    if item_id not in GIFTS or tid == m.from_user.id: return await m.reply("Ошибка!")
    u = get_user(m.from_user)
    if u[0] < GIFTS[item_id]['price']: return await m.reply("Мало денег!")
    give_item(m.from_user.id, tid, GIFTS[item_id]['price'], item_id)
    await m.reply(f"🎁 {m.from_user.first_name} подарил {tname} {GIFTS[item_id]['emoji']}!")

@dp.message(Command("giftlove"))
async def cmd_giftlove(m: types.Message, command: CommandObject):
    u = get_user(m.from_user)
    if not u[5] or not command.args: return await m.reply("Ошибка!")
    iid = command.args.strip()
    if iid not in GIFTS or u[0] < GIFTS[iid]['price']: return await m.reply("Ошибка!")
    p_name, _ = get_user_by_id(u[5]); give_item(m.from_user.id, u[5], GIFTS[iid]['price'], iid)
    await m.reply(f"💝 Подарок для {p_name} доставлен!")

# --- РПГ, ТОП, РЕФ ---
async def action(m, e, t_txt):
    target = m.reply_to_message.from_user.first_name if m.reply_to_message else (m.text.split()[1] if len(m.text.split()) > 1 else "воздух")
    await m.reply(f"<b>{m.from_user.first_name}</b> {e} {t_txt} <b>{target}</b>", parse_mode="HTML")

@dp.message(Command("hug"))
async def hug(m: types.Message): await action(m, "🫂", "обнял(а)")
@dp.message(Command("kiss"))
async def kiss(m: types.Message): await action(m, "💋", "поцеловал(а)")
@dp.message(Command("slap"))
async def slap(m: types.Message): await action(m, "👊", "дал(а) леща")
@dp.message(Command("fuck"))
async def fuck(m: types.Message): await action(m, "🔞", "оттрахал(а)")

@dp.message(F.text.lower().in_({"поцеловать", "кусь", "оттрахать", "куни", "минет", "ласкать щеку"}))
async def text_rpg(m: types.Message):
    acts = {"поцеловать": ("💋", "поцеловал(а)"), "кусь": ("🦷", "сделал(а) кусь"), "оттрахать": ("🔞", "оттрахал(а)"), "куни": ("👅", "сделал(а) куни"), "минет": ("🍌", "сделал(а) минет"), "ласкать щеку": ("🥰", "поласкал(а) щеку")}
    e, t = acts[m.text.lower()]; target = m.reply_to_message.from_user.first_name if m.reply_to_message else "воздух"
    await m.reply(f"<b>{m.from_user.first_name}</b> {e} {t} <b>{target}</b>", parse_mode="HTML")

@dp.message(F.text.lower() == "сделать комплимент")
async def send_comp(m: types.Message):
    target = m.reply_to_message.from_user.first_name if m.reply_to_message else "себе"
    await m.reply(f"<b>{m.from_user.first_name}</b> -> <b>{target}</b>: <i>{random.choice(COMPLIMENTS)}</i>", parse_mode="HTML")

@dp.message(Command("top"))
async def top(m: types.Message):
    conn = sqlite3.connect('loot.db'); cur = conn.cursor()
    cur.execute("SELECT name, exp FROM users ORDER BY exp DESC LIMIT 10")
    rows = cur.fetchall(); conn.close(); txt = "🏆 <b>ТОП МАГНАТОВ</b>\n\n"
    for i, r in enumerate(rows, 1): txt += f"{i}. {r[0]} — {r[1]}$\n"
    await m.reply(txt, parse_mode="HTML")

@dp.message(Command("ref"))
async def ref(m: types.Message):
    me = await bot.get_me(); await m.reply(f"🔗 Ссылка: <code>https://t.me/{me.username}?start={m.from_user.id}</code>", parse_mode="HTML")

# --- МИНЫ ---
g_m = {}
@dp.message(Command("min"))
async def mines(m: types.Message):
    f = [0]*21 + [1]*4; random.shuffle(f); g_m[m.from_user.id] = {"f": f, "s": 5, "w": 0, "o": []}
    kb = InlineKeyboardBuilder()
    for i in range(25): kb.button(text="❓", callback_data=f"mi_{i}")
    await m.reply("💣 <b>Минное поле:</b>", reply_markup=kb.adjust(5).as_markup(), parse_mode="HTML")

@dp.callback_query(F.data.startswith("mi_"))
async def mi_cb(c: types.CallbackQuery):
    uid = c.from_user.id
    if uid not in g_m: return
    idx = int(c.data.split("_")[1]); g = g_m[uid]
    if idx in g["o"]: return
    g["s"] -= 1; g["o"].append(idx)
    if g["f"][idx] == 0: g["w"] += random.randint(20, 60)
    if g["s"] > 0:
        kb = InlineKeyboardBuilder()
        for i in range(25): kb.button(text="❓" if i not in g["o"] else ("💣" if g["f"][i] else "✅"), callback_data=f"mi_{i}")
        await c.message.edit_text(f"Собрано: {g['w']}$ | Ходов: {g['s']}", reply_markup=kb.adjust(5).as_markup())
    else:
        conn = sqlite3.connect('loot.db'); cur = conn.cursor()
        cur.execute("UPDATE users SET exp = exp + ? WHERE id = ?", (g['w'], uid)); conn.commit(); conn.close()
        await c.message.edit_text(f"🏁 Итог: <b>+{g['w']}$</b>", parse_mode="HTML"); del g_m[uid]

async def main():
    init_db(); print("Бот запущен!"); await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
    
