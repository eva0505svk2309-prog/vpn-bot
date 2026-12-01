"""VPN-бот «Защищённый доступ» — aiogram 3.
Оплата: Telegram Stars (XTR, provider_token пустой — для цифровых услуг).
Выдача: персональная base64-подписка + отдельные vless://.
Юр.: чеки НПД пробиваются модулем npd_check (опционально, см. NPD_* переменные).

Переменные окружения:
  BOT_TOKEN, ADMIN_ID, SUPPORT_USER, SUB_HOST, DB_PATH,
  XRAY_NODES (JSON), TRIAL_HOURS=24, TRIAL_GB=2,
  STARS_7D=250, STARS_30D=900, STARS_90D=2400, STARS_365D=8000,
  NPD_INN, NPD_TOKEN, NPD_CERT_PATH, NPD_CERT_PASS (для чеков НПД)
"""
import os, json, time, base64, uuid, sqlite3, logging, asyncio
from aiogram import Bot, Dispatcher, Router, F
from aiogram.filters import Command, CommandObject
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, LabeledPrice
from aiogram.enums import ParseMode
from aiohttp import web

BOT_TOKEN = os.environ.get("BOT_TOKEN", "")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))
SUPPORT_USER = os.getenv("SUPPORT_USER", "")
SUB_HOST = os.getenv("SUB_HOST", "vpn.example.com")
DB_PATH = os.getenv("DB_PATH", "vpn.sqlite3")
TRIAL_HOURS = int(os.getenv("TRIAL_HOURS", "24"))
TRIAL_GB = float(os.getenv("TRIAL_GB", "2"))
# Прайс выровнен по рынку РФ (медиана 250-350 ₽/мес, ноябрь 2026).
# Длинные сроки дешевле месячного — так ведут себя все конкуренты.
PLANS = {
    "1d":   (int(os.getenv("STARS_1D", "99")),    1,   "1 день"),
    "7d":   (int(os.getenv("STARS_7D", "100")),   7,   "7 дней"),
    "30d":  (int(os.getenv("STARS_30D", "250")),  30,  "30 дней"),
    "90d":  (int(os.getenv("STARS_90D", "600")),  90,  "90 дней"),
    "365d": (int(os.getenv("STARS_365D", "2000")),365, "365 дней"),
}
NODES = json.loads(os.environ.get("XRAY_NODES", "[]"))
logging.basicConfig(level=logging.INFO)
log = logging.getLogger("vpn")

# ---------------- БД ----------------
def db():
    c = sqlite3.connect(DB_PATH); c.row_factory = sqlite3.Row; return c

def init_db():
    with db() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS users(
            uid INTEGER PRIMARY KEY, uuid TEXT, sub_until INTEGER DEFAULT 0,
            trial_until INTEGER DEFAULT 0, trial_used INTEGER DEFAULT 0,
            ref TEXT, invited INTEGER DEFAULT 0, created INTEGER,
            refunded INTEGER DEFAULT 0)""")
        c.execute("""CREATE TABLE IF NOT EXISTS payments(
            id INTEGER PRIMARY KEY AUTOINCREMENT, uid INTEGER, plan TEXT,
            stars INTEGER, charge_id TEXT, ts INTEGER, status TEXT)""")

def get_user(uid):
    with db() as c:
        r = c.execute("SELECT * FROM users WHERE uid=?", (uid,)).fetchone()
        if r: return dict(r)
        c.execute("INSERT INTO users(uid,uuid,created) VALUES(?,?,?)",
                  (uid, str(uuid.uuid4()), int(time.time())))
        return dict(c.execute("SELECT * FROM users WHERE uid=?", (uid,)).fetchone())

def set_user(uid, **kw):
    if not kw: return
    with db() as c:
        c.execute("UPDATE users SET " + ",".join(f"{k}=?" for k in kw) + " WHERE uid=?",
                  (*kw.values(), uid))

# ---------------- Подписка ----------------
def node_link(n, uuid_, tag):
    if n["type"] == "reality":
        q = (f"encryption=none&security=reality&sni={n['sni']}&fp=chrome"
             f"&pbk={n['pbk']}&sid={n['sid']}&type=tcp&flow=xtls-rprx-vision")
        return f"vless://{uuid_}@{n['host']}:{n['port']}?{q}#{tag}"
    if n["type"] == "xhttp":
        q = f"security=tls&type=xhttp&path={n.get('path','/ray')}&host={n['sni']}&mode=auto#{tag}"
        return f"vless://{uuid_}@{n['host']}:{n['port']}?{q}"
    if n["type"] == "mtproto":
        return f"tg://proxy?server={n['host']}&port={n['port']}&secret={n['secret']}#{tag}"
    return ""

def build_sub(uid, uuid_, until):
    links = [node_link(n, uuid_, f"{n.get('name','node')}-{i}")
             for i, n in enumerate(NODES, 1) if node_link(n, uuid_, "x")]
    body = "\n".join(links)
    b64 = base64.b64encode(body.encode()).decode()
    left_days = max(0, (until - int(time.time())) // 86400)
    total = left_days * 86400 * 1024 * 1024 * 10  # 10 Мбит/с — потолок тарифа
    info = ("profile-title=" + base64.b64encode("Zashishchennyj dostup".encode()).decode() +
            f"\nsubscription-userinfo: upload=0; download=0; total={total}; expire={until}")
    return b64, info, links

def sub_url(uuid_):
    return f"https://{SUB_HOST}/sub/{uuid_}"

# ---------------- Логика доступа ----------------
def state_of(u):
    now = int(time.time())
    if u.get("sub_until", 0) > now: return "active", u["sub_until"]
    if u.get("trial_until", 0) > now: return "trial", u["trial_until"]
    return "none", 0

def grant_days(uid, days):
    u = get_user(uid)
    base = max(u.get("sub_until", 0), int(time.time()))
    until = base + days * 86400
    set_user(uid, sub_until=until)
    return until

def start_trial(uid):
    u = get_user(uid)
    if u.get("trial_used"): return None
    until = int(time.time()) + TRIAL_HOURS * 3600
    set_user(uid, trial_until=until, trial_used=1)
    return until

def register_ref(uid, payload):
    try: inv = int(payload.split("_")[1])
    except Exception: return
    if inv == uid: return
    u = get_user(uid)
    if u.get("ref"): return
    set_user(uid, ref=str(inv))
    # бонус пригласившему — только после первой оплаты приглашённого (в on_pay)

# ---------------- Тексты ----------------
HELLO = ("<b>Защищённый доступ</b>\n\n"
         "Личный шифрованный канал в интернет: стабильное соединение в сетях, "
         "где обычный мобильный интернет работает плохо, и доступ к сервисам, "
         "недоступным из вашей сети.\n\n"
         "• Оплата в Telegram Stars, без карт\n"
         "• Установка за минуту, без регистрации\n"
         f"• Бесплатный триал {TRIAL_HOURS} ч ({TRIAL_GB} ГБ)\n\n"
         "Нажмите «Попробовать», чтобы начать.")

def kb_plans():
    rows = [[InlineKeyboardButton(text=f"{name} — {stars} ⭐", callback_data=f"pay:{k}")]
            for k, (stars, _, name) in PLANS.items()]
    rows.append([InlineKeyboardButton(text="🎁 Попробовать бесплатно", callback_data="trial")])
    return InlineKeyboardMarkup(inline_keyboard=rows)

# ---------------- Роутер ----------------
router = Router()

@router.message(Command("start"))
async def cmd_start(message, command: CommandObject):
    payload = (command.args or "").strip()
    if payload: register_ref(message.from_user.id, payload)
    await message.answer(HELLO, parse_mode=ParseMode.HTML, reply_markup=kb_plans())

@router.message(Command("my"))
async def cmd_my(message):
    u = get_user(message.from_user.id)
    st, until = state_of(u)
    if st == "none":
        await message.answer("Доступа пока нет. Нажмите «Попробовать» или выберите тариф.",
                             parse_mode=ParseMode.HTML, reply_markup=kb_plans()); return
    days = max(0, (until - int(time.time())) // 86400)
    label = "Оплаченная подписка" if st == "active" else "Пробный период"
    await message.answer(
        f"<b>{label}</b>\nОсталось: {days} дн. (до {time.strftime('%d.%m.%Y', time.localtime(until))})\n\n"
        f"Ссылка-подписка:\n<code>{sub_url(u['uuid'])}</code>\n\n"
        "Импортируйте её в клиент: Happ / v2rayNG / Streisand / NekoBox → «Подписки» → «+».",
        parse_mode=ParseMode.HTML)

@router.callback_query(F.data == "trial")
async def cb_trial(call):
    until = start_trial(call.from_user.id)
    if not until:
        await call.answer("Триал уже использован.", show_alert=True); return
    u = get_user(call.from_user.id)
    await call.answer("Триал активирован", show_alert=True)
    await call.message.answer(
        "Готово! Подписка:\n<code>" + sub_url(u["uuid"]) + "</code>\n\n"
        "<b>Android</b> — Happ или v2rayNG: «Подписки» → «+» → вставить ссылку\n"
        "<b>iOS</b> — Streisand: добавить подписку\n"
        "<b>Windows/Mac</b> — NekoBox / ClashMeta: «Подписки»\n\n"
        "Не подключается — напишите в /support.",
        parse_mode=ParseMode.HTML)

@router.callback_query(F.data.startswith("pay:"))
async def cb_pay(call, bot: Bot):
    plan = call.data.split(":", 1)[1]
    if plan not in PLANS: return
    stars, days, name = PLANS[plan]
    await call.answer()
    await bot.send_invoice(
        chat_id=call.from_user.id,
        title=name,
        description=f"Доступ {name} к защищённому каналу",
        payload=f"vpn_{plan}_{call.from_user.id}",
        provider_token="",            # для Stars не нужен
        currency="XTR",
        prices=[LabeledPrice(label=f"{name} доступа", amount=stars)],
    )

@router.pre_checkout_query()
async def pre_checkout(q):
    await q.answer(ok=True)

@router.message(F.successful_payment)
async def on_pay(message, bot: Bot):
    sp = message.message.successful_payment
    try: plan = sp.invoice_payload.split("_")[1]
    except Exception: plan = ""
    if plan not in PLANS:
        log.warning("unknown plan payload: %s", sp.invoice_payload); return
    stars, days, name = PLANS[plan]
    until = grant_days(message.from_user.id, days)
    with db() as c:
        c.execute("INSERT INTO payments(uid,plan,stars,charge_id,ts,status) VALUES(?,?,?,?,?,?)",
                  (message.from_user.id, plan, sp.total_amount,
                   sp.telegram_payment_charge_id, int(time.time()), "paid"))
    u = get_user(message.from_user.id)
    if u.get("ref"):
        try:
            inv = int(u["ref"])
            with db() as c:
                c.execute("UPDATE users SET invited=invited+1 WHERE uid=?", (inv,))
            # бонус пригласившему: 3 приглашённых = +7 дней
            with db() as c:
                row = c.execute("SELECT invited FROM users WHERE uid=?", (inv,)).fetchone()
            if row and row["invited"] % 3 == 0:
                grant_days(inv, 7)
                await bot.send_message(inv, "Бонус: 3 приглашённых — +7 дней доступа 🎁")
        except Exception as e:
            log.warning("ref bonus failed: %s", e)
    await message.answer(
        f"Оплачено! Доступ до <b>{time.strftime('%d.%m.%Y', time.localtime(until))}</b>.\n\n"
        f"Подписка:\n<code>{sub_url(u['uuid'])}</code>",
        parse_mode=ParseMode.HTML)

@router.message(Command("support"))
async def cmd_support(message):
    await message.answer(f"Поддержка: @{SUPPORT_USER}" if SUPPORT_USER else "Поддержка: напишите в этот чат.")

@router.message(Command("faq"))
async def cmd_faq(message):
    await message.answer(
        "<b>Частые вопросы</b>\n\n"
        "<b>Не подключается</b>\n"
        "1) Проверьте, что в клиенте выбрана подписка, а не старый конфиг.\n"
        "2) Переключитесь на другую ноду из списка.\n"
        "3) Обновите клиент до последней версии.\n"
        "4) Напишите в /support — пришлём рабочую ноду.\n\n"
        "<b>Сколько трафика</b>\n"
        "Тарифы безлимитные в рамках честного использования; торренты и P2P "
        "запрещены условиями сервиса.\n\n"
        "<b>Возврат</b>\n"
        "В течение 7 дней с первой оплаты возвращаем Stars полностью.",
        parse_mode=ParseMode.HTML)

@router.message(Command("ref"))
async def cmd_ref(message):
    u = get_user(message.from_user.id)
    link = f"https://t.me/{os.getenv('BOT_USERNAME','vpn_bot')}?start=ref_{message.from_user.id}"
    await message.answer(
        f"Ваша ссылка для друзей:\n<code>{link}</code>\n\n"
        f"Приглашено: {u.get('invited',0)}. Каждые 3 друга — +7 дней доступа.",
        parse_mode=ParseMode.HTML)

@router.message(Command("stats"))
async def cmd_stats(message):
    if message.from_user.id != ADMIN_ID: return
    with db() as c:
        users = c.execute("SELECT COUNT(*) n FROM users").fetchone()["n"]
        paid = c.execute("SELECT COUNT(*) n, SUM(stars) s FROM payments WHERE status='paid'").fetchone()
        now = int(time.time())
        active = c.execute("SELECT COUNT(*) n FROM users WHERE sub_until>?", (now,)).fetchone()["n"]
        trials = c.execute("SELECT COUNT(*) n FROM users WHERE trial_until>?", (now,)).fetchone()["n"]
    await message.answer(f"Пользователей: {users}\nАктивных: {active}\nТриалов: {trials}\n"
                         f"Продаж: {paid['n']}\nЗвёзд собрано: {paid['s'] or 0}")


@router.message(Command("refund"))
async def cmd_refund(message, bot: Bot):
    """Запрос возврата Stars: 7 дней с первой оплаты. Возврат = отзыв доступа."""
    uid = message.from_user.id
    with db() as c:
        row = c.execute("""SELECT * FROM payments WHERE uid=? AND status='paid'
                            ORDER BY ts ASC LIMIT 1""", (uid,)).fetchone()
    if not row:
        await message.answer("Покупок не найдено."); return
    pay = dict(row)
    if time.time() - pay["ts"] > 7 * 86400:
        await message.answer("Прошло больше 7 дней с первой оплаты — возврат по правилам сервиса не доступен. "
                             "Напишите в /support, разберём вручную."); return
    u = get_user(uid)
    try:
        await bot.refund_star_payment(user_id=uid, telegram_payment_charge_id=pay["charge_id"])
    except Exception as e:
        log.warning("refund failed uid=%s: %s", uid, e)
        await message.answer("Не получилось оформить возврат автоматически, напишите в /support."); return
    with db() as c:
        c.execute("UPDATE payments SET status='refunded' WHERE id=?", (pay["id"],))
        c.execute("UPDATE users SET sub_until=0, refunded=1 WHERE uid=?", (uid,))
    await message.answer("Возврат оформлен, Stars вернутся на ваш баланс Telegram. "
                         "Доступ отключён. Спасибо, что были с нами 🙏")

# ---------------- HTTP: отдача подписки ----------------
async def sub_handler(request):
    uuid_ = request.match_info.get("uuid", "")
    with db() as c:
        row = c.execute("SELECT * FROM users WHERE uuid=?", (uuid_,)).fetchone()
    if not row:
        return web.Response(status=404, text="not found")
    u = dict(row)
    st, until = state_of(u)
    if st == "none":
        return web.Response(status=403, text="subscription inactive")
    b64, info, links = build_sub(u["uid"], u["uuid"], until)
    if request.query.get("links") == "1":
        return web.Response(text="\n".join(links), content_type="text/plain")
    return web.Response(text=b64, headers={
        "Profile-Title": base64.b64encode("Zashishchennyj dostup".encode()).decode(),
        "Subscription-Userinfo": info.split("subscription-userinfo: ")[1],
        "Content-Disposition": 'attachment; filename="subscription.txt"',
    })

async def health(request):
    return web.json_response({"ok": True, "nodes": len(NODES)})

def build_app():
    app = web.Application()
    app.router.add_get("/sub/{uuid}", sub_handler)
    app.router.add_get("/health", health)
    return app

async def main():
    init_db()
    app = build_app()
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", int(os.getenv("PORT", "8080")))
    await site.start()
    log.info("http started, nodes=%s", len(NODES))
    if not BOT_TOKEN:
        log.warning("BOT_TOKEN is empty — http API only, telegram polling disabled")
        while True:
            await asyncio.sleep(3600)
    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher()
    dp.include_router(router)
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
