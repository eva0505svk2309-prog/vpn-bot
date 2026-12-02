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
import os, json, time, base64, uuid, sqlite3, logging, asyncio, html
import traceback
from aiogram import Bot, Dispatcher, Router, F
from aiogram.filters import Command, CommandObject
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, LabeledPrice, WebAppInfo
from aiogram.enums import ParseMode
from aiohttp import web
import aiohttp as aiohttp_session
import xray_admin

BOT_TOKEN = os.environ.get("BOT_TOKEN", "")

BOT_USERNAME = os.getenv("BOT_USERNAME", "")
SUB_HOST = os.getenv("SUB_HOST", "vpn.example.com")
CHANNEL_URL = os.getenv("CHANNEL_URL", "https://t.me/zashishchenny_dostup_official")
WEB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web")
DB_PATH = os.getenv("DB_PATH", "vpn.sqlite3")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0") or 0)
SUPPORT_USER = os.getenv("SUPPORT_USER", "")
ADMIN_TOKEN = os.getenv("ADMIN_TOKEN", "")
MAP_PATH = os.getenv("XRAY_MAP_PATH", "xray_clients.json")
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
            refunded INTEGER DEFAULT 0, node_pref TEXT DEFAULT '', provisioned INTEGER DEFAULT 0)""")
        # миграция: добавить новые колонки в существующую таблицу
        cols = {r[1] for r in c.execute("PRAGMA table_info(users)").fetchall()}
        for name, decl in (("node_pref", "TEXT DEFAULT ''"), ("provisioned", "INTEGER DEFAULT 0")):
            if name not in cols:
                try:
                    c.execute(f"ALTER TABLE users ADD COLUMN {name} {decl}")
                    log.info("migrated: added %s to users", name)
                except Exception as e:
                    log.warning("migration %s failed: %s", name, e)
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
        if c.total_changes == 0:
            c.execute("INSERT OR IGNORE INTO users(uid,uuid,created) VALUES(?,?,?)",
                      (uid, str(uuid.uuid4()), int(time.time())))
            c.execute("UPDATE users SET " + ",".join(f"{k}=?" for k in kw) + " WHERE uid=?",
                      (*kw.values(), uid))

# ---------------- Подписка ----------------
def node_link(n, uuid_, tag):
    """Ссылка на ноду. Отсутствующие поля не должны ронять выдачу подписки."""
    ntype = n.get("type", "reality")
    host = n.get("host", "")
    port = n.get("port", 443)
    if not host:
        return ""
    if ntype == "reality":
        q = (f"encryption=none&security=reality&sni={n.get('sni','')}&fp=chrome"
             f"&pbk={n.get('pbk','')}&sid={n.get('sid','')}&type=tcp&flow=xtls-rprx-vision")
        return f"vless://{uuid_}@{host}:{port}?{q}#{tag}"
    if ntype == "xhttp":
        q = (f"security=tls&type=xhttp&path={n.get('path','/ray')}"
             f"&host={n.get('sni','')}&mode=auto&allowInsecure=1"
             f"&sni={n.get('sni','')}&fp=chrome")
        return f"vless://{uuid_}@{host}:{port}?{q}#{tag}"
    if ntype == "mtproto":
        return f"tg://proxy?server={host}&port={port}&secret={n.get('secret','')}#{tag}"
    return ""


def ordered_nodes(uid):
    """Ноды в порядке предпочтения: выбранная пользователем — первой."""
    pref = (get_user(uid).get("node_pref") or "") if uid else ""
    if not pref:
        return list(NODES)
    hit = [n for n in NODES if n.get("name") == pref]
    rest = [n for n in NODES if n.get("name") != pref]
    return hit + rest

def build_sub(uid, uuid_, until):
    nodes = ordered_nodes(uid)
    links = []
    for i, n in enumerate(nodes, 1):
        link = node_link(n, uuid_, f"{n.get('name','node')}-{i}")
        if link:
            links.append(link)
    # MTProto-ссылки — в начало: работают прямо в Telegram, без клиента
    links.sort(key=lambda l: 0 if l.startswith("tg://") else 1)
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

async def provision(uid):
    """Создать клиента Xray на нодах для пользователя. UUID = его личный uuid."""
    u = get_user(uid)
    uuid_ = u["uuid"]
    if u.get("provisioned") and await xray_admin.ensure_client(uuid_):
        return True
    ok = await xray_admin.add_client(uuid_)
    if ok:
        set_user(uid, provisioned=1)
    else:
        log.error("provision failed uid=%s", uid)
    return ok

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

# ---------------- Скорость до нод ----------------
async def probe_node(host, port=443, timeout=4.0, rounds=2):
    """TCP-рукопожатие до ноды: чем меньше, тем быстрее маршрут от сервера."""
    best = None
    for _ in range(rounds):
        t0 = time.perf_counter()
        try:
            r, w = await asyncio.wait_for(asyncio.open_connection(host, port), timeout)
            w.close()
            try: await w.wait_closed()
            except Exception: pass
            ms = (time.perf_counter() - t0) * 1000
            best = ms if best is None else min(best, ms)
        except Exception:
            continue
    return best

async def rank_nodes():
    res = await asyncio.gather(*[probe_node(n.get("host"), int(n.get("port", 443))) for n in NODES])
    rows = []
    for n, ms in zip(NODES, res):
        rows.append({"name": n.get("name"), "host": n.get("host"), "ms": round(ms) if ms else None})
    rows.sort(key=lambda r: (r["ms"] is None, r["ms"] if r["ms"] is not None else 0))
    return rows

# ---------------- Тексты ----------------
HELLO = ("<b>Защищённый доступ</b>\n\n"
         "Личный шифрованный канал в интернет: стабильное соединение в сетях, "
         "где обычный мобильный интернет работает плохо, и доступ к сервисам, "
         "недоступным из вашей сети.\n\n"
         "• Оплата в Telegram Stars, без карт\n"
         "• Установка за минуту, без регистрации\n"
         f"• Бесплатный триал {TRIAL_HOURS} ч ({TRIAL_GB} ГБ)\n\n"
         "Нажмите «Попробовать», чтобы начать.")

def kb_plans(uid=None):
    rows = [[InlineKeyboardButton(text=f"{name} — {stars} ⭐", callback_data=f"pay:{k}")]
            for k, (stars, _, name) in PLANS.items()]
    rows.append([InlineKeyboardButton(text="🎁 Попробовать бесплатно", callback_data="trial")])
    rows.append([InlineKeyboardButton(text="📖 Как подключить (без Telegram)", url=f"https://{SUB_HOST}/?uid={uid or ''}"),
                 InlineKeyboardButton(text="⚡ Скорость серверов", callback_data="speed")])
    rows.append([InlineKeyboardButton(text="📶 Усилитель интернета", url=f"https://{SUB_HOST}/boost"),
                 InlineKeyboardButton(text="📄 Оферта и правила", url=f"https://{SUB_HOST}/terms")])
    return InlineKeyboardMarkup(inline_keyboard=rows)

# ---------------- Роутер ----------------
router = Router()

@router.message(Command("boost"))
async def cmd_boost(message):
    """Как использовать сервис как усилитель мобильного интернета."""
    u = get_user(message.from_user.id)
    st, until = state_of(u)
    if st == "none":
        await message.answer("Сначала нужен доступ — нажмите «Попробовать» в боте.",
                             parse_mode=ParseMode.HTML, reply_markup=kb_plans(message.from_user.id)); return
    await message.answer(
        "<b>Усилитель мобильного интернета</b>\n\n"
        "Сервис выводит трафик на европейские серверы по защищённому каналу — там, где оператор режет или душит сайты, соединение идёт ровнее.\n\n"
        "Короткий чек-лист:\n"
        "1. Клиент: Happ / v2rayNG / Streisand / NekoBox.\n"
        "2. Вставьте ссылку-подписку и обновите её.\n"
        "3. Включите <b>туннельный режим</b> (весь трафик), а не прокси для отдельных приложений.\n"
        "4. Оставьте <b>авто-выбор сервера</b>, чтобы клиент сам переключался на быструю ноду.\n"
        "5. Тяжёлые приложения можно вынести в «раздельное туннелирование», чтобы не просела связь.\n\n"
        "<b>Не хотите ставить клиент?</b> В подписке есть строка <code>tg://proxy…</code> — это MTProto, он включает защищённый канал прямо внутри Telegram, без отдельного приложения.\n\n"
        "Подробности: https://" + SUB_HOST + "/boost",
        parse_mode=ParseMode.HTML)

async def boost_page_handler(request):
    uid = request.query.get("uid", "")
    botname = BOT_USERNAME or "zashishchenny_dostup_bot"
    html_ = (BOOST_HTML
             .replace("__BOT__", f"https://t.me/{botname}")
             .replace("__UUID__", uid or "demo"))
    return web.Response(text=html_, content_type="text/html")

@router.message(Command("start"))
async def cmd_start(message, command: CommandObject):
    payload = (command.args or "").strip()
    if payload: register_ref(message.from_user.id, payload)
    await message.answer(HELLO, parse_mode=ParseMode.HTML, reply_markup=kb_plans(message.from_user.id))

@router.message(Command("my"))
async def cmd_my(message):
    u = get_user(message.from_user.id)
    st, until = state_of(u)
    if st == "none":
        await message.answer("Доступа пока нет. Нажмите «Попробовать» или выберите тариф.",
                             parse_mode=ParseMode.HTML, reply_markup=kb_plans(message.from_user.id)); return
    days = max(0, (until - int(time.time())) // 86400)
    label = "Оплаченная подписка" if st == "active" else "Пробный период"
    await message.answer(
        f"<b>{label}</b>\nОсталось: {days} дн. (до {time.strftime('%d.%m.%Y', time.localtime(until))})\n\n"
        f"Ссылка-подписка:\n<code>{sub_url(u['uuid'])}</code>\n\n"
        "Импортируйте её в клиент: Happ / v2rayNG / Streisand / NekoBox → «Подписки» → «+».",
        parse_mode=ParseMode.HTML,
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🚀 Открыть в клиенте", url=f"https://{SUB_HOST}/open-client?uid={u['uuid']}&url={sub_url(u['uuid'])}")],
            [InlineKeyboardButton(text="💳 Тарифы и оплата", url=f"https://{SUB_HOST}/app")],
            [InlineKeyboardButton(text="⚡ Проверить скорость", callback_data="speed"),
             InlineKeyboardButton(text="📶 Усилитель интернета", url=f"https://{SUB_HOST}/boost")],
            [InlineKeyboardButton(text="📢 Канал сервиса", url=CHANNEL_URL)],
        ]))

@router.message(Command("reprovision"))
async def cmd_reprovision(message):
    """Пересоздать клиента Xray (если сервер сбросил конфиг)."""
    if message.from_user.id != ADMIN_ID:
        await message.answer("Недостаточно прав."); return
    set_user(message.from_user.id, provisioned=0)
    ok = await provision(message.from_user.id)
    await message.answer("Пересоздано." if ok else "Не получилось — проверьте /api/nodes.",
                         parse_mode=ParseMode.HTML)

@router.message(Command("speed"))
async def cmd_speed(message):
    await message.answer("Замеряю скорость до серверов…")
    rows = await rank_nodes()
    lines = []
    for i, r in enumerate(rows, 1):
        mark = "🏅" if i == 1 else " "
        val = f"{r['ms']} мс" if r["ms"] is not None else "нет ответа"
        lines.append(f"{mark} {i}. <b>{html.escape(r['name'])}</b> — {val}")
    best = rows[0]["name"] if rows else ""
    await message.answer(
        "Скорость до серверов:\n" + "\n".join(lines) +
        "\n\nБыстрее всего отвечает: <b>" + html.escape(best) + "</b>.\n"
        "Он уже стоит первым в вашей подписке. Чтобы закрепить: /node " + best,
        parse_mode=ParseMode.HTML)

@router.message(Command("node"))
async def cmd_node(message, command: CommandObject):
    arg = (command.args or "").strip()
    names = [n.get("name") for n in NODES]
    if not arg:
        rows = await rank_nodes()
        lines = [f"{i}. {html.escape(r['name'])} — {r['ms'] if r['ms'] is not None else '—'} мс"
                 for i, r in enumerate(rows, 1)]
        await message.answer("Доступные серверы:\n" + "\n".join(lines) +
                             "\n\nВыбрать: /node <имя>", parse_mode=ParseMode.HTML); return
    match = next((n for n in names if n.lower() == arg.lower() or n.lower().startswith(arg.lower())), None)
    if not match:
        await message.answer("Такого сервера нет. Доступные: " + ", ".join(names)); return
    set_user(message.from_user.id, node_pref=match)
    u = get_user(message.from_user.id)
    await message.answer("Готово, первым в подписке теперь: <b>" + html.escape(match) + "</b>\n\n"
                         "Обновите подписку в клиенте, чтобы сработало.",
                         parse_mode=ParseMode.HTML)

@router.callback_query(F.data == "trial")
async def cb_trial(call):
    until = start_trial(call.from_user.id)
    if not until:
        await call.answer("Триал уже использован.", show_alert=True); return
    u = get_user(call.from_user.id)
    await call.answer("Триал активирован", show_alert=True)
    if not await provision(call.from_user.id):
        await call.message.answer("⚠️ Не удалось завести подключение на сервере — попробуйте ещё раз через минуту "
                                  "или напишите в /support.")
    await call.message.answer(
        "Готово! Подписка:\n<code>" + sub_url(u["uuid"]) + "</code>\n\n"
        "<b>Android</b> — Happ или v2rayNG: «Подписки» → «+» → вставить ссылку\n"
        "<b>iOS</b> — Streisand: добавить подписку\n"
        "<b>Windows/Mac</b> — NekoBox / ClashMeta: «Подписки»\n\n"
        "Не подключается — напишите в /support.",
        parse_mode=ParseMode.HTML,
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🚀 Открыть в клиенте", url=f"https://{SUB_HOST}/open-client?uid={u['uuid']}&url={sub_url(u['uuid'])}")],
            [InlineKeyboardButton(text="📖 Инструкция (без Telegram)", url=f"https://{SUB_HOST}/?uid={u['uuid']}"),
             InlineKeyboardButton(text="📢 Канал", url=CHANNEL_URL)],
        ]))

@router.callback_query(F.data == "speed")
async def cb_speed(call):
    await call.answer("Замеряю…")
    rows = await rank_nodes()
    lines = []
    for i, r in enumerate(rows, 1):
        mark = "🏅" if i == 1 else " "
        val = f"{r['ms']} мс" if r["ms"] is not None else "нет ответа"
        lines.append(f"{mark} {i}. <b>{html.escape(r['name'])}</b> — {val}")
    best = rows[0]["name"] if rows else ""
    u = get_user(call.from_user.id)
    await call.message.answer(
        "Скорость до серверов:\n" + "\n".join(lines) +
        f"\n\nБыстрее отвечает <b>{html.escape(best)}</b> — он уже первый в вашей подписке."
        f"\n\nОткрыть подробности: https://{SUB_HOST}/?uid={u['uuid']}",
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
    sp = message.successful_payment
    try: plan = sp.invoice_payload.split("_")[1]
    except Exception: plan = ""
    if plan not in PLANS:
        log.warning("unknown plan payload: %s", sp.invoice_payload); return
    stars, days, name = PLANS[plan]
    uid = message.from_user.id
    charge = sp.telegram_payment_charge_id
    # идемпотентность: повторный successful_payment не должен начислять дни дважды
    with db() as c:
        row = c.execute("SELECT id FROM payments WHERE charge_id=? AND status='paid'", (charge,)).fetchone()
    if row:
        u0 = get_user(uid)
        log.info("payment %s already recorded, skip grant", charge)
        until0 = grant_days(uid, 0)
        await message.answer(
            "Оплата уже зачислена. Доступ до <b>%s</b>.\n\nПодписка:\n<code>%s</code>"
            % (time.strftime('%d.%m.%Y', time.localtime(until0)), sub_url(u0['uuid'])),
            parse_mode=ParseMode.HTML)
        return
    until = grant_days(uid, days)
    with db() as c:
        c.execute("INSERT INTO payments(uid,plan,stars,charge_id,ts,status) VALUES(?,?,?,?,?,?)",
                  (message.from_user.id, plan, sp.total_amount,
                   sp.telegram_payment_charge_id, int(time.time()), "paid"))
    if not await provision(message.from_user.id):
        log.error("provision after payment failed uid=%s", message.from_user.id)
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

@router.message(Command("app"))
async def cmd_app(message, bot: Bot):
    """Открыть Mini App с тарифами."""
    await message.answer(
        "Тарифы и оплата — в приложении:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="💳 Тарифы", web_app=WebAppInfo(url=f"https://{SUB_HOST}/app"))],
        ]))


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
    return web.json_response({"ok": True, "nodes": len(NODES),
                              "db_path": DB_PATH, "map_path": MAP_PATH,
                              "cleanup": CLEANUP_STATE, "watch": WATCH_STATE})


# ---------------- Веб: разрыв замкнутого круга ----------------
# Проблема: если VPN раздаётся только внутри Telegram, то без VPN в Telegram не попасть.
# Решение: подписка отдаётся по обычной HTTPS-ссылке (работает и без Telegram),
# а лендинг подсказывает: включите VPN по прямой ссылке-конфигу, затем открывайте Telegram.

LANDING = """<!doctype html>
<html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Защищённый доступ</title>
<style>
:root{--bg:#0f1115;--fg:#e8eaed;--mut:#9aa0a6;--acc:#4f8cff;--card:#171a21}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif}
.wrap{max-width:680px;margin:0 auto;padding:28px 20px 64px}
h1{font-size:26px;margin:0 0 6px}
.lead{color:var(--mut);margin:0 0 24px}
.card{background:var(--card);border:1px solid #232733;border-radius:14px;padding:18px;margin:0 0 14px}
.card h2{font-size:17px;margin:0 0 8px}
.card p{margin:0 0 10px;color:#c6cad1;font-size:15px}
ol,ul{margin:6px 0 0;padding-left:20px;color:#c6cad1;font-size:15px}
li{margin:4px 0}
a.btn{display:block;text-align:center;background:var(--acc);color:#fff;text-decoration:none;
  padding:14px 18px;border-radius:12px;font-weight:600;margin:10px 0 4px}
a.btn.ghost{background:#232733;color:var(--fg);font-weight:500}
code{background:#0b0d11;padding:2px 6px;border-radius:6px;font-size:13px;word-break:break-all}
.kv{display:flex;justify-content:space-between;padding:8px 0;border-bottom:1px solid #232733;font-size:15px}
.kv:last-child{border-bottom:0}
.pill{display:inline-block;background:#1d2a44;color:#9cc0ff;padding:3px 10px;border-radius:999px;font-size:13px}
.foot{color:var(--mut);font-size:13px;margin-top:26px}
</style></head><body><div class="wrap">
<h1>Защищённый доступ</h1>
<p class="lead">Личный шифрованный канал в интернет. Оплата в Telegram Stars, установка за минуту.</p>

<div class="card">
<h2>Как начать <span class="pill">3 шага</span></h2>
<p>Подписку можно получить и настроить <b>до Telegram</b> — ссылки ниже работают в обычном браузере.</p>
<ol>
<li>Откройте бота <a href="__BOT__" target="_blank">@zashishchenny_dostup_bot</a> и нажмите «Попробовать» — выдадут ссылку-подписку.</li>
<li>Установите клиент: Android — <b>Happ</b> или <b>v2rayNG</b>, iOS — <b>Streisand</b>, Windows/Mac — <b>NekoBox</b> или <b>ClashMeta</b>.</li>
<li>В клиенте: «Подписки» → «+» → вставьте ссылку → включите тумблер.</li>
</ol>
<a class="btn" href="__BOT__">Открыть бота</a>
</div>

<div class="card">
<h2>Если Telegram не открывается</h2>
<p>Прямая ссылка на конфигурацию не требует Telegram — её можно импортировать в клиент сразу:</p>
<a class="btn ghost" href="/sub/__UUID__?links=1">Скачать конфигурацию (vless, .txt)</a>
<p>На iOS откройте эту ссылку в Safari и выберите «Открыть в Streisand».</p>
</div>

<div class="card">
<h2>🛟 Резервный контур (XHTTP/CDN)</h2>
<p>Кроме прямых подключений, в подписке есть <b>XHTTP-нода</b> — соединение идёт поверх HTTPS и маскируется под обычный веб-трафик. Если обычные ноды замедлились или их заблокировали, клиент переключится на неё.</p>
<p>Отдельного действия не нужно: нода входит в ту же ссылку-подписку, клиент сам выбирает доступную.</p>
</div>

<div class="card">
<h2>📡 Работает прямо в Telegram (MTProto)</h2>
<p>Этот способ — для случая, когда установить отдельный клиент нельзя или лень. Ссылка активирует прокси <b>внутри самого Telegram</b>: включили — и Telegram пошёл через защищённый канал.</p>
<p>Не нужен отдельный клиент, не нужен VPN-туннель в системе. Именно этот вариант снимает «замкнутый круг»: Telegram включает прокси сам, ещё до открытия приложения.</p>
<ol>
<li>Откройте бота и возьмите ссылку подписки — там есть строка <code>tg://proxy…</code>.</li>
<li>Нажмите на неё в Telegram — прокси включится. В настройках Telegram: Настройки → Данные и память → Тип соединения → «Использовать прокси».</li>
<li>Если прокси включился, Telegram сразу пойдёт через наш сервер.</li>
</ol>
<p>MTProto-нода доступна всегда, даже если другие серверы временно замедлились.</p>
</div>

<div class="card">
<h2>📶 Усилитель мобильного интернета</h2>
<p>Если мобильная сеть режет или душит отдельные сайты и приложения — сервис выводит трафик на европейские серверы по защищённому каналу, и соединение идёт ровнее.</p>
<p>Что делать: включить <b>туннельный режим</b> в клиенте, оставить <b>авто-выбор сервера</b>, а тяжёлые приложения вынести в «раздельное туннелирование». И да — сначала включите VPN, потом открывайте Telegram, иначе получится замкнутый круг.</p>
<a class="btn ghost" href="/boost">Как это работает</a>
</div>

<div class="card">
<h2>Если мобильный интернет слабый</h2>
<p>Клиент умеет <b>автоматически менять сервер</b>: замер скорости до всех нод идёт в фоне.</p>
<ul>
<li>В боте: <code>/speed</code> — текущие задержки, <code>/node &lt;имя&gt;</code> — закрепить сервер.</li>
<li>В клиенте включите «авто-выбор сервера» — тогда при обрыве трафик пойдёт через резервную ноду.</li>
</ul>
<a class="btn ghost" href="t.me/__BOTNAME__">Проверить скорость в боте</a>
</div>

<div class="card">
<h2>Тарифы</h2>
<div class="kv"><span>1 день</span><span>99 ⭐</span></div>
<div class="kv"><span>7 дней</span><span>100 ⭐</span></div>
<div class="kv"><span>30 дней</span><span>250 ⭐</span></div>
<div class="kv"><span>90 дней</span><span>600 ⭐</span></div>
<div class="kv"><span>365 дней</span><span>2000 ⭐</span></div>
<p style="margin-top:12px">Бесплатный триал: 24 часа / 2 ГБ.</p>
</div>

<p class="foot">Канал с новостями и инструкциями: <a href="__CHANNEL__" target="_blank">@zashishchenny_dostup_official</a></p>
</div></body></html>"""

async def landing(request):
    uid = request.query.get("uid", "")
    botname = BOT_USERNAME or "zashishchenny_dostup_bot"
    html_ = (LANDING
             .replace("__BOT__", f"https://t.me/{botname}")
             .replace("__BOTNAME__", botname)
             .replace("__CHANNEL__", CHANNEL_URL)
             .replace("__UUID__", uid or "demo"))
    return web.Response(text=html_, content_type="text/html")

OPEN_CLIENT_HTML = """<!doctype html>
<html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Открыть в клиенте — Защищённый доступ</title>
<style>
:root{--bg:#0f1115;--fg:#e8eaed;--mut:#9aa0a6;--acc:#4f8cff;--card:#171a21}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.6 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif}
.wrap{max-width:560px;margin:0 auto;padding:28px 20px 64px}
h1{font-size:24px;margin:0 0 6px}.lead{color:var(--mut);margin:0 0 22px}
.card{background:var(--card);border:1px solid #232733;border-radius:14px;padding:18px;margin:0 0 14px}
.btn{display:block;text-align:center;background:var(--acc);color:#fff;text-decoration:none;padding:14px;border-radius:11px;margin:0 0 10px;font-weight:600}
.btn.ghost{background:#232733}
code{background:#0b0d11;padding:3px 7px;border-radius:6px;font-size:13px;word-break:break-all}
small{color:var(--mut)}
</style></head><body><div class="wrap">
<h1>Подключиться без Telegram</h1>
<p class="lead">Шаг 1 — установите клиент. Шаг 2 — откройте подписку. Шаг 3 — включите VPN и только потом запускайте Telegram.</p>
<div class="card">
<a class="btn" href="__HAPP__">Открыть в Happ (Android)</a>
<a class="btn ghost" href="__V2RAY__">Открыть в v2rayNG (Android)</a>
<a class="btn ghost" href="__SUB__">Скопировать ссылку подписки</a>
</div>
<div class="card"><b>Если клиент не установлен</b><br>
<small>Happ — Google Play, «Happ». v2rayNG — GitHub, «v2rayNG». На iOS — Streisand, на ПК — NekoBox или ClashMeta.</small></div>
<div class="card"><b>Подписка</b><br><code>__SUB__</code></div>
<small>Если подписка не открылась — скопируйте ссылку вручную и вставьте в клиент в разделе «Подписки».</small>
</div></body></html>"""


async def open_client(request):
    """Страница-обрыв замкнутого круга: подключиться к VPN без Telegram.

    Без VPN не зайти в Telegram -> значит конфиг должен отдаваться по обычной
    HTTPS-ссылке, а не из-под Telegram. Здесь — кнопки импорта в клиент.
    """
    uid = request.query.get("uid", "").strip()
    url = request.query.get("url", "").strip()
    if not uid:
        uid = request.query.get("uuid", "").strip()
    if not url:
        url = request.query.get("sub", "").strip()
    if not url:
        # подписку восстанавливаем по uid из БД
        try:
            uid_i = int(uid)
        except Exception:
            uid_i = 0
        if uid_i:
            with db() as c:
                row = c.execute("SELECT uuid FROM users WHERE uid=?", (uid_i,)).fetchone()
            if row:
                url = sub_url(row["uuid"])
    if not url:
        return web.Response(status=400, text="missing uid or url")
    import urllib.parse
    q = urllib.parse.quote(url, safe="")
    html = (OPEN_CLIENT_HTML
            .replace("__HAPP__", f"happ://start-from=subscription&url={q}")
            .replace("__V2RAY__", f"v2rayng://install-sub?url={q}")
            .replace("__SUB__", url))
    return web.Response(text=html, content_type="text/html")



BOOST_HTML = """<!doctype html>
<html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Усилитель мобильного интернета — Защищённый доступ</title>
<style>
:root{--bg:#0f1115;--fg:#e8eaed;--mut:#9aa0a6;--acc:#4f8cff;--card:#171a21;--gold:#f5c451}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.6 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif}
.wrap{max-width:720px;margin:0 auto;padding:28px 20px 64px}
h1{font-size:25px;margin:0 0 6px}
.lead{color:var(--mut);margin:0 0 22px}
.card{background:var(--card);border:1px solid #232733;border-radius:14px;padding:18px;margin:0 0 14px}
.card h2{font-size:17px;margin:0 0 8px}
.card p{margin:0 0 10px;color:#c6cad1;font-size:15px}
ol,ul{margin:6px 0;padding-left:20px;color:#c6cad1;font-size:15px}
li{margin:6px 0}
b{color:#fff}
code{background:#0b0d11;padding:2px 6px;border-radius:6px;font-size:13px;word-break:break-all}
.kv{display:flex;justify-content:space-between;padding:8px 0;border-bottom:1px solid #232733;font-size:15px}
.kv:last-child{border-bottom:0}
.pill{display:inline-block;background:#1d2a44;color:#9cc0ff;padding:3px 10px;border-radius:999px;font-size:13px}
.note{color:var(--mut);font-size:13px;margin-top:10px}
a{color:var(--acc)}
.btn{display:block;text-align:center;background:var(--acc);color:#fff;text-decoration:none;padding:13px;border-radius:11px;margin:10px 0 4px;font-weight:600}
.btn.ghost{background:#232733;color:var(--fg);font-weight:500}
</style></head><body><div class="wrap">
<h1>Усилитель мобильного интернета</h1>
<p class="lead">Как использовать «Защищённый доступ», когда мобильная сеть сама по себе слабая.</p>

<div class="card">
<h2>Коротко</h2>
<p>Сервис не ускоряет интернет сам по себе. Он <b>выводит трафик на серверы в Европе по защищённому каналу</b> и обходит сети, где ваш оператор режет или замедляет отдельные сайты и приложения.</p>
<p>Практический эффект: там, где мобильный интернет «заикается» на Telegram, YouTube, почте — соединение идёт через другую сеть и работает ровнее.</p>
</div>

<div class="card">
<h2>1. Подготовка</h2>
<ol>
<li>Оплатите доступ в боте — подписка нужна, чтобы получить ссылку.</li>
<li>Установите клиент: Android — <b>Happ</b> или <b>v2rayNG</b>, iOS — <b>Streisand</b>, Windows/Mac — <b>NekoBox</b> или <b>ClashMeta</b>.</li>
<li>Вставьте ссылку-подписку: «Подписки» → «+» → вставьте → обновить.</li>
</ol>
</div>

<div class="card">
<h2>2. Режим «усиления»</h2>
<ul>
<li>В клиенте включите <b>VPN как единственный маршрут</b> (whole-device / tunnel mode), а не «через прокси» для отдельных приложений.</li>
<li>Оставьте <b>авто-выбор сервера</b>: клиент меряет задержку до всех нод и переключается сам, если текущая стала медленной.</li>
<li>Что именно маршрутизировать, решает режим <b>«Раздельное туннелирование»</b> (split tunneling): в него можно отправить только тяжёлые приложения, а мессенджеры оставить на обычной сети — так связь не просядет при слабом сигнале.</li>
</ul>
</div>

<div class="card">
<h2>3. Если не хочется ставить отдельный клиент</h2>
<p>В подписке есть строка <code>tg://proxy…</code> — это <b>MTProto</b>. Он включает защищённый канал <b>внутри самого Telegram</b>, без отдельного приложения и без VPN-туннеля в системе.</p>
<p>Это и есть решение «замкнутого круга»: Telegram поднимает прокси сам, поэтому его не нужно открывать «после включения VPN» — он сам себя настраивает.</p>
<p>Если же вы работаете не только в Telegram (браузер, почта, приложения) — тогда нужен клиент и туннельный режим, как описано выше.</p>
</div>

<div class="card">
<h2>4. Если всё равно тормозит</h2>
<div class="kv"><span>Пинг выше 200 мс</span><span>выберите другую ноду в боте: /speed</span></div>
<div class="kv"><span>Обрывы в 4G</span><span>включите «авто-выбор» в клиенте</span></div>
<div class="kv"><span>Дуэт SIM</span><span>вынесите SIM с интернетом в отдельный слот</span></div>
<div class="kv"><span>Экономия трафика</span><span>сжатие в клиенте, если поддерживается</span></div>
</div>

<div class="card">
<h2>5. Чего сервис не делает</h2>
<ul>
<li>Не увеличивает скорость вашего мобильного оператора.</li>
<li>Не работает, если на телефоне вообще нет сети.</li>
<li>Не обходит блокировку самого Telegram, если вы уже внутри Telegram и не включили VPN в клиенте — сначала включите VPN, потом открывайте мессенджер.</li>
</ul>
</div>

<div class="card">
<h2>Порядок включения</h2>
<p><b>Сначала включите VPN в клиенте, потом открывайте Telegram и другие приложения.</b> Обратный порядок даёт «замкнутый круг»: приложение не запустится, пока не поднимется туннель.</p>
<a class="btn" href="__BOT__">Открыть бота</a>
<a class="btn ghost" href="/sub/__UUID__?links=1">Скачать конфигурацию (vless, .txt)</a>
</div>

<p class="note">Сервис предоставляет шифрованный доступ к сети. Ответственность за соблюдение законов и правил оператора связи лежит на пользователе.</p>
</div></body></html>"""

TERMS_HTML = """<!doctype html>
<html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Оферта и правила — Защищённый доступ</title>
<style>
:root{--bg:#0f1115;--fg:#e8eaed;--mut:#9aa0a6;--acc:#4f8cff;--card:#171a21}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.6 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif}
.wrap{max-width:760px;margin:0 auto;padding:28px 20px 72px}
h1{font-size:26px;margin:0 0 4px}
h2{font-size:19px;margin:26px 0 8px}
.lead{color:var(--mut);margin:0 0 22px}
.card{background:var(--card);border:1px solid #232733;border-radius:14px;padding:18px 20px;margin:0 0 14px}
.card p{margin:0 0 10px;color:#c6cad1}
.card ul{margin:6px 0;padding-left:20px;color:#c6cad1}
.card li{margin:5px 0}
small{color:var(--mut)}
a{color:var(--acc)}
.btn{display:block;text-align:center;background:var(--acc);color:#fff;text-decoration:none;padding:13px;border-radius:11px;margin:0 0 12px;font-weight:600}
</style></head><body><div class="wrap">
<h1>Оферта и правила использования</h1>
<p class="lead">Сервис «Защищённый доступ» · Telegram-бот @zashishchenny_dostup_bot</p>

<div class="card"><h2>1. Предмет</h2>
<p>Исполнитель предоставляет доступ к сервису удалённого доступа (VPN) через сеть, а Заказчик оплачивает подписку. Услуга оказывается в виде технической возможности шифрованного подключения к серверам Исполнителя.</p></div>

<div class="card"><h2>2. Стоимость и оплата</h2>
<p>Оплата производится внутренней валютой Telegram (Stars) за период подписки. Оплата перечисляется на счёт Исполнителя в режиме НПД (налог на профессиональный доход). Стоимость указана в боте. Автоматическое продление не производится: подписка продлевается только по новой оплате.</p></div>

<div class="card"><h2>3. Что даёт подписка</h2>
<ul>
<li>Персональный доступ к серверам Исполнителя на срок оплаченной подписки.</li>
<li>Один активный клиент (одно устройство или профиль) на период подписки.</li>
<li>Бесплатный пробный период (триал) — один раз, срок и объём указаны в боте.</li>
<li>Ограничение по трафику за период подписки — <b>10 Мбит/с (эквивалент скорости), фактический объём трафика — в соответствии с тарифом</b>. При исчерпании лимита доступ приостанавливается до следующего периода; оплаченный срок при этом не продлевается.</li>
<li>Возможность переключения между серверами и закрепления предпочтительного сервера.</li>
</ul></div>

<div class="card"><h2>3-1. Реферальная программа</h2>
<p>Заказчик может пригласить друзей по своей реферальной ссылке. За каждые три активированных приглашённых пригласитель получает <b>7 дней</b> доступа в подарок. Начисление происходит автоматически в боте. Накопительные дни не обмениваются на деньги и не переносятся на другую подписку. При злоупотреблениях (накрутка, оплата с одного аккаунта) Исполнитель вправе аннулировать начисленный бонус.</p></div>

<ul>
<li>Персональный доступ к серверам Исполнителя на срок оплаченной подписки.</li>
<li>Один активный клиент (одно устройство или профиль) на период подписки.</li>
<li>Бесплатный пробный период (триал) — один раз, срок и объём указаны в боте.</li>
</ul></div>

<div class="card"><h2>4. Обязанности Заказчика</h2>
<ul>
<li>Не использовать сервис для противоправных действий и для распространения запрещённого контента.</li>
<li>Не передавать учётные данные и ссылки-подписки третьим лицам.</li>
<li>Не предпринимать действий по деанонимизации, сканированию и нагрузке на серверы сверх обычного использования.</li>
<li>Обеспечить собственную безопасность устройства и не публиковать персональные данные при обращении в поддержку.</li>
</ul></div>

<div class="card"><h2>5. Возврат</h2>
<p>Если подключение технически невозможно по причинам на стороне Исполнителя, Заказчик вправе запросить возврат неиспользованного периода пропорционально. Обращения принимаются в боте в разделе поддержки в течение 24 часов с момента обнаружения неисправности.</p>
<p><b>Порядок возврата Stars:</b></p>
<ol>
<li>Заказчик отправляет команду /refund в боте не позднее 7 календарных дней с момента первой оплаты.</li>
<li>Возврат оформляется через Telegram (Fragment) на тот же аккаунт, которым была произведена оплата.</li>
<li>При оформлении возврата доступ Заказчика прекращается: клиент удаляется с серверов Исполнителя, подписка аннулируется.</li>
<li>Возврату подлежит сумма, фактически списанная за Stars, за вычетом уже использованного периода — пропорционально оставшимся дням.</li>
<li>Срок зачисления возврата — до 7 рабочих дней с момента оформления.</li>
</ol>
<p>Если автоматический возврат по команде недоступен, обращение обрабатывается вручную через поддержку.</p></div>

<div class="card"><h2>5-1. Использование как «усилителя мобильного интернета»</h2>
<p>Сервис предоставляет шифрованный доступ к сети. Он не изменяет параметры сети оператора связи и не увеличивает скорость мобильного интернета. Заказчик вправе использовать подключение для устойчивого доступа к ресурсам, доступность которых ограничена его оператором, включая мессенджеры. За соблюдение законов, правил оператора связи и условий тарифа отвечает Заказчик. Подробности — в разделе <a href="/boost">«Усилитель мобильного интернета»</a>.</p></div>

<div class="card"><h2>6. Ограничение ответственности</h2>
<p>Исполнитель не гарантирует бесперебойной работы сервиса, включая перебои у хостинг-провайдера, изменения сетевой инфраструктуры и ограничения на стороне Заказчика. Исполнитель не отвечает за убытки, возникшие из-за использования или невозможности использования сервиса.</p></div>

<div class="card"><h2>7. Данные</h2>
<p>Бот хранит: Telegram ID, идентификатор подключения, дату начала и окончания подписки, суммы оплат, реферальный код. Эти данные не передаются третьим лицам, кроме случаев, предусмотренных законом, и не используются для рассылок. Подписку можно удалить командой в поддержке.</p></div>

<div class="card"><h2>8. Изменение условий</h2>
<p>Исполнитель вправе изменить условия. Новая редакция публикуется по этой ссылке и действует с момента публикации. Продолжая пользоваться сервисом, Заказчик подтверждает согласие с новой редакцией.</p></div>

<div class="card"><h2>9. Разрешение споров</h2>
<p>Споры решаются в досудебном порядке в переписке с Исполнителем. Применяется право Российской Федерации.</p></div>

<a class="btn" href="https://t.me/zashishchenny_dostup_bot">К боту</a>
<small>Редакция от 1 декабря 2026 г. Исполнитель: самозанятый, НПД, чек выдаётся по запросу.</small>
</div></body></html>"""


MINI_APP_HTML = """<!doctype html>
<html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Тарифы — Защищённый доступ</title>
<style>
:root{--bg:#0f1115;--fg:#e8eaed;--mut:#9aa0a6;--acc:#4f8cff;--card:#171a21;--gold:#f5c451}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif}
.wrap{max-width:520px;margin:0 auto;padding:26px 18px 64px}
h1{font-size:24px;margin:0 0 4px}.lead{color:var(--mut);margin:0 0 20px}
.card{background:var(--card);border:1px solid #232733;border-radius:14px;padding:16px 18px;margin:0 0 12px;display:flex;justify-content:space-between;align-items:center;gap:14px}
.p{font-weight:600}.d{color:var(--mut);font-size:13px;margin-top:3px}
.price{color:var(--gold);font-weight:700;white-space:nowrap}
.stars{color:var(--mut);font-size:12px}
.note{color:var(--mut);font-size:13px;margin-top:18px}
a{color:var(--acc)}
</style></head><body><div class="wrap">
<h1>Доступ</h1>
<p class="lead">Оплата Telegram Stars. Подписка начинается сразу после оплаты.</p>
__PLANS__
<p class="note">Тарифы продлеваются на срок покупки. Возврат Stars — 7 дней, если доступ не выдан.
Оферта и правила: <a href="/terms">/terms</a>.</p>
</div></body></html>"""


def mini_app_page(request):
    """Mini App: список тарифов. Оплата идёт кнопками в боте (deep-link)."""
    rows = []
    for key, (stars, days, name) in PLANS.items():
        rows.append(
            f'<div class="card"><div><div class="p">{html.escape(name)}</div>'
            f'<div class="d">Полный доступ, все ноды</div></div>'
            f'<div><div class="price">\u2b50 {stars}</div>'
            f'<div class="stars">{days} дн.</div></div></div>')
    page = MINI_APP_HTML.replace("__PLANS__", "\n".join(rows))
    return web.Response(text=page, content_type="text/html")


async def terms_page(request):
    return web.Response(text=TERMS_HTML, content_type="text/html")

def admin_ok(request):
    """Доступ только для админа: заголовок X-Admin-Token или uid в query."""
    tok = os.getenv("ADMIN_TOKEN", "")
    hdr = request.headers.get("X-Admin-Token", "")
    if tok and hdr == tok:
        return True
    return request.query.get("uid", "") == str(ADMIN_ID)

async def provision_api(request):
    """Создать клиента Xray для пользователя (ops)."""
    if not admin_ok(request):
        return web.json_response({"error": "forbidden"}, status=403)
    uid = int(request.query.get("uid", "0"))
    ok = await provision(uid)
    u = get_user(uid)
    return web.json_response({"uid": uid, "ok": ok, "uuid": u.get("uuid"),
                              "provisioned": u.get("provisioned", 0)})

async def restore_api(request):
    """Восстановить запись пользователя (ops): uuid + триал + provisioned."""
    if not admin_ok(request):
        return web.json_response({"error": "forbidden"}, status=403)
    uid = int(request.query.get("uid", "0"))
    uuid_ = request.query.get("uuid", "").strip()
    if not uuid_:
        return web.json_response({"error": "uuid required"}, status=400)
    hours = int(request.query.get("trial_hours", "0"))
    now = int(time.time())
    get_user(uid)  # гарантируем, что строка есть — иначе UPDATE ничего не меняет
    kw = {"uuid": uuid_}
    if hours > 0:
        kw["trial_until"] = now + hours * 3600
        kw["trial_used"] = 1
    set_user(uid, **kw)
    prov = await provision(uid)
    u = get_user(uid)
    return web.json_response({"uid": uid, "uuid": u.get("uuid"), "ok": prov,
                              "trial_until": u.get("trial_until"), "sub_until": u.get("sub_until"),
                              "provisioned": u.get("provisioned")})

async def db_api(request):
    """Состояние БД по пользователю (ops)."""
    if not admin_ok(request):
        return web.json_response({"error": "forbidden"}, status=403)
    uid = int(request.query.get("uid", "0"))
    u = get_user(uid)
    with db() as c:
        pays = [dict(r) for r in c.execute("SELECT * FROM payments WHERE uid=? ORDER BY ts DESC LIMIT 10", (uid,)).fetchall()]
    # карта должна отражать реальное состояние нод, иначе в ней копятся мёртвые uuid
    try:
        await xray_admin.recover_map()
    except Exception as e:
        log.error("recover_map failed: %s", traceback.format_exc())
        return web.json_response({"user": u, "payments": pays, "error": str(e)[:300],
                                  "clients": xray_admin._load_map()})
    return web.json_response({"user": u, "payments": pays,
                              "clients": xray_admin._load_map()})

async def refund_api(request):
    """Зафиксировать возврат: платёж -> refunded, доступ снять, клиента снести (ops)."""
    if not admin_ok(request):
        return web.json_response({"error": "forbidden"}, status=403)
    uid = int(request.query.get("uid", "0"))
    charge = request.query.get("charge_id", "").strip()
    stars = int(request.query.get("stars", "0"))
    plan = request.query.get("plan", "30d")
    now = int(time.time())
    get_user(uid)
    with db() as c:
        if charge:
            row = c.execute("SELECT id FROM payments WHERE charge_id=? AND status='paid'",
                            (charge,)).fetchone()
            if row:
                c.execute("UPDATE payments SET status='refunded' WHERE id=?", (row["id"],))
                logged = True
            else:
                c.execute("INSERT INTO payments(uid,plan,stars,charge_id,ts,status) "
                          "VALUES(?,?,?,?,?,?)", (uid, plan, stars, charge, now, "refunded"))
                logged = True
        else:
            logged = False
    # доступ снимаем полностью: и подписку, и триал
    set_user(uid, sub_until=0, trial_until=0, trial_used=1, refunded=1)
    u = get_user(uid)
    # клиента Xray сносим с нод
    removed = False
    if u.get("uuid"):
        try:
            removed = await xray_admin.del_client(u["uuid"])
        except Exception as e:
            log.error("del_client failed: %s", traceback.format_exc())
    set_user(uid, provisioned=0)
    return web.json_response({"uid": uid, "payment_logged": logged, "client_removed": removed,
                              "sub_until": u.get("sub_until"), "trial_until": u.get("trial_until"),
                              "refunded": u.get("refunded"), "provisioned": u.get("provisioned")})


async def cleanup_api(request):
    """Запустить проход очистки вручную + показать состояние (ops)."""
    if not admin_ok(request):
        return web.json_response({"error": "forbidden"}, status=403)
    try:
        await cleanup_once()
        CLEANUP_STATE["last_run"] = int(time.time())
        CLEANUP_STATE["last_error"] = ""
        CLEANUP_STATE["runs"] += 1
    except Exception as e:
        CLEANUP_STATE["last_error"] = str(e)[:200]
    return web.json_response({"cleanup": CLEANUP_STATE,
                              "clients": xray_admin._load_map()})

async def diag_api(request):
    """Диагностика: прогнать recover_map и вернуть трейсбек, если что-то падает."""
    if not admin_ok(request):
        return web.json_response({"error": "forbidden"}, status=403)
    out = {"map_path": MAP_PATH, "db_path": DB_PATH, "ssh_hosts": xray_admin.SSH_HOSTS,
           "ssh_timeout": xray_admin.SSH_TIMEOUT, "has_key": bool(xray_admin.SSH_KEY_B64)}
    try:
        m = await asyncio.wait_for(xray_admin.recover_map(), timeout=40)
        out["recover_map"] = "ok"
        out["clients"] = m
    except Exception as e:
        out["recover_map"] = "FAIL"
        out["error"] = str(e)[:300]
        out["traceback"] = traceback.format_exc()[-1500:]
    try:
        out["nodes_ready"] = await asyncio.wait_for(xray_admin.nodes_ready(), timeout=40)
    except Exception as e:
        out["nodes_ready"] = "FAIL: %s" % str(e)[:200]
    return web.json_response(out)

async def clients_api(request):
    """Список клиентов, заведённых на нодах."""
    if not admin_ok(request):
        return web.json_response({"error": "forbidden"}, status=403)
    return web.json_response({"clients": xray_admin._load_map()})

_nodes_cache = {"ts": 0, "rows": []}


async def nodes_api(request):
    """Готовность нод: SSH доступен, Xray активен, сколько клиентов.

    SSH-опрос не должен висеть дольше таймаута клиента — кэшируем результат.
    """
    now = int(time.time())
    if now - _nodes_cache["ts"] < 60 and _nodes_cache["rows"]:
        return web.json_response({"nodes": _nodes_cache["rows"], "cached": True})
    try:
        rows = await asyncio.wait_for(xray_admin.nodes_ready(), timeout=12)
        _nodes_cache.update({"ts": now, "rows": rows})
        return web.json_response({"nodes": rows})
    except Exception as e:
        log.warning("nodes_ready failed: %s", e)
        return web.json_response({"nodes": _nodes_cache["rows"], "stale": True,
                                  "error": str(e)[:200]})

async def speed_api(request):
    rows = await rank_nodes()
    return web.json_response({"nodes": rows})


@web.middleware
async def error_mw(request, handler):
    """Любая необработанная ошибка — 500 с трейсбеком в ответе (в проде это чинится быстро)."""
    try:
        return await handler(request)
    except web.HTTPException:
        raise
    except Exception as e:
        log.error("unhandled %s %s: %s", request.method, request.path, traceback.format_exc())
        return web.json_response({"error": "internal", "detail": str(e)[:200],
                                  "traceback": traceback.format_exc()[-1200:]}, status=500)


async def status_api(request):
    """Сводка для внешнего мониторинга: одна проверка вместо нескольких (ops)."""
    if not admin_ok(request):
        return web.json_response({"error": "forbidden"}, status=403)
    now = int(time.time())
    with db() as c:
        users = c.execute("SELECT COUNT(*) n FROM users").fetchone()["n"]
        active = c.execute("SELECT COUNT(*) n FROM users WHERE sub_until>?", (now,)).fetchone()["n"]
        trials = c.execute("SELECT COUNT(*) n FROM users WHERE trial_until>?", (now,)).fetchone()["n"]
        paid = c.execute("SELECT COUNT(*) n, COALESCE(SUM(stars),0) s FROM payments WHERE status='paid'").fetchone()
        unpaid = c.execute("SELECT COUNT(*) n FROM payments WHERE status='paid' AND uid NOT IN "
                           "(SELECT uid FROM users WHERE sub_until>? OR trial_until>?)", (now, now)).fetchone()["n"]
    nodes = await xray_admin.nodes_ready()
    return web.json_response({
        "ok": all(n.get("active") for n in nodes) and WATCH_STATE.get("fails", 0) == 0,
        "ts": now,
        "users": users, "active": active, "trials": trials,
        "paid_count": paid["n"], "stars_total": paid["s"],
        "paid_without_access": unpaid,
        "nodes": nodes,
        "watch": WATCH_STATE,
        "cleanup": CLEANUP_STATE,
    })


def build_app():
    app = web.Application(middlewares=[error_mw])
    app.router.add_get("/sub/{uuid}", sub_handler)
    app.router.add_get("/health", health)
    app.router.add_get("/", landing)
    app.router.add_get("/open-client", open_client)
    app.router.add_get("/api/speed", speed_api)
    app.router.add_get("/api/nodes", nodes_api)
    app.router.add_get("/terms", terms_page)
    app.router.add_get("/app", mini_app_page)
    app.router.add_get("/app/", mini_app_page)
    app.router.add_get("/offer", terms_page)
    app.router.add_get("/api/provision", provision_api)
    app.router.add_get("/api/clients", clients_api)
    app.router.add_get("/api/diag", diag_api)
    app.router.add_get("/api/cleanup", cleanup_api)
    app.router.add_get("/api/restore", restore_api)
    app.router.add_get("/api/db", db_api)
    app.router.add_get("/api/refund", refund_api)
    app.router.add_get("/api/status", status_api)
    app.router.add_get("/boost", boost_page_handler)
    return app

CLEANUP_STATE = {"last_run": 0, "last_error": "", "runs": 0, "removed": 0, "checked": 0}


async def cleanup_once():
    """Один проход: убрать с нод клиентов, у которых истёк доступ."""
    now = int(time.time())
    with db() as c:
        # клиент сносим только когда истёк И триал, И подписка.
        # Условие OR сносило бы клиента у оплативших, у которых истёк триал.
        rows = c.execute(
            "SELECT uid, uuid FROM users WHERE uuid!='' "
            "AND (sub_until<=0 OR sub_until<?) AND (trial_until<=0 OR trial_until<?)",
            (now, now)).fetchall()
    CLEANUP_STATE["checked"] = len(rows)
    for r in rows:
        ok = await xray_admin.del_client(r["uuid"])
        if ok:
            set_user(r["uid"], provisioned=0)
            CLEANUP_STATE["removed"] += 1
            log.info("cleanup uid=%s uuid=%s", r["uid"], r["uuid"])
    return len(rows)


async def cleanup_loop():
    """Первый проход — сразу при старте, дальше раз в час."""
    while True:
        try:
            await cleanup_once()
            CLEANUP_STATE["last_run"] = int(time.time())
            CLEANUP_STATE["last_error"] = ""
            CLEANUP_STATE["runs"] += 1
        except Exception as e:
            CLEANUP_STATE["last_error"] = str(e)[:200]
            log.warning("cleanup error: %s", e)
        await asyncio.sleep(3600)


# ---------------- Мониторинг ----------------
WATCH_HOST = os.getenv("WATCH_HOST", "")     # host, который пингуем (пусто = self)
WATCH_INTERVAL = int(os.getenv("WATCH_INTERVAL", "300"))
WATCH_STATE = {"last_ok": 0, "last_error": "", "fails": 0, "checks": 0}


_session = None


def _get_session():
    global _session
    if _session is None or _session.closed:
        _session = aiohttp_session.ClientSession()
    return _session


async def _watch_once():
    """Проверить, что сайт и ключевые эндпоинты отвечают."""
    host = WATCH_HOST or os.getenv("RAILWAY_PUBLIC_DOMAIN", "")
    url = f"https://{host}/health" if host else \
          f"http://127.0.0.1:{os.getenv('PORT', '8080')}/health"
    try:
        async with _get_session().get(url, timeout=aiohttp_session.ClientTimeout(total=15)) as r:
            body = await r.text()
            if r.status != 200 or '"ok"' not in body:
                raise RuntimeError(f"status={r.status} body={body[:120]}")
        WATCH_STATE["last_ok"] = int(time.time())
        WATCH_STATE["last_error"] = ""
        WATCH_STATE["fails"] = 0
    except Exception as e:
        WATCH_STATE["fails"] += 1
        WATCH_STATE["last_error"] = str(e)[:200]
        log.error("watchdog failed (%s): %s", WATCH_STATE["fails"], e)
        # три провала подряд — пишем админу
        if WATCH_STATE["fails"] == 3 and BOT_TOKEN and ADMIN_ID:
            try:
                bot = Bot(token=BOT_TOKEN)
                await bot.send_message(
                    ADMIN_ID,
                    "\u26a0\ufe0f VPN-бот не отвечает 3 проверки подряд.\n"
                    f"Ошибка: {WATCH_STATE['last_error']}")
            except Exception as e2:
                log.error("watchdog alert failed: %s", e2)


async def watch_loop():
    while True:
        try:
            await _watch_once()
        except Exception as e:
            log.warning("watch loop error: %s", e)
        WATCH_STATE["checks"] += 1
        await asyncio.sleep(WATCH_INTERVAL)


# ---------------- Mini App: подключение к Telegram ----------------
async def setup_webapp(bot: Bot):
    """Регистрируем Mini App: кнопка меню и команда /app открывают тарифы."""
    url = f"https://{SUB_HOST}/app"
    try:
        await bot.set_chat_menu_button(menu_button=WebAppInfo(url=url))
    except Exception as e:
        log.warning("menu button failed: %s", e)
    try:
        await bot.set_my_commands([
            Command("start", "Попробовать"),
            Command("app", "Тарифы и оплата"),
            Command("my", "Моя подписка"),
            Command("speed", "Замерить скорость"),
            Command("node", "Выбрать сервер"),
            Command("ref", "Пригласить друга"),
            Command("faq", "Вопросы"),
            Command("support", "Поддержка"),
        ])
    except Exception as e:
        log.warning("set commands failed: %s", e)


async def main():
    init_db()
    app = build_app()
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", int(os.getenv("PORT", "8080")))
    await site.start()
    log.info("http started, nodes=%s", len(NODES))
    if not BOT_TOKEN:
        log.warning("BOT_TOKEN empty — http only")
        while True:
            await asyncio.sleep(3600)
    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher()
    dp.include_router(router)
    asyncio.create_task(cleanup_loop())
    asyncio.create_task(watch_loop())
    asyncio.create_task(setup_webapp(bot))
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
