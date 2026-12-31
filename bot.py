import re, hashlib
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
import os
import re, json, time, base64, uuid, sqlite3, logging, asyncio
from promo import (safe_text, parse_src, seed_posts, CONTENT_PLAN,  # noqa: E402
                   lead_text, LEAD_MAGNETS, LEAD_SRC)
import external  # noqa: E402
import promo_codes  # noqa: E402
import ruble_pay  # noqa: E402
import html
import traceback
from aiogram import Bot, Dispatcher, Router, F
from aiogram.filters import Command, CommandObject
from aiogram.types import (InlineKeyboardMarkup, InlineKeyboardButton, LabeledPrice,
                          WebAppInfo, BotCommand, MenuButtonWebApp)
from aiogram.enums import ParseMode
from aiohttp import web
import aiohttp as aiohttp_session
import xray_admin
import mira_ref  # noqa: E402

BOT_TOKEN = os.environ.get("BOT_TOKEN", "")

BOT_USERNAME = os.getenv("BOT_USERNAME", "")
SUB_HOST = os.getenv("SUB_HOST", "vpn.example.com")
CHANNEL_URL = os.getenv("CHANNEL_URL", "https://t.me/zashishchenny_dostup_official")

# Постоянная ссылка на наш Android-клиент (последняя опубликованная версия).
APK_VERSION = "1.0.32"
APK_VERSION_CODE = 32
# Единый клиент (com.zdostup.app): апдейтер + выбор сервера + обход для приложений.
APK_URL = ("https://github.com/eva0505svk2309-prog/zdostup-app/releases/download/"
           f"v{APK_VERSION}/zashishchenny-dostup-{APK_VERSION}.apk")
APK_NOTES = ("Обновление 1.0.31: клиент больше не падает с ForegroundServiceDidNotStartInTimeException — "
             "foreground-уведомление поднимается несколькими способами подряд, и в диагностику "
             "пишется, какой сработал. Приложение ходит на мобильный домен vpn.domstareishin.ru "
             "(запасной — railway), поэтому профиль показывает реальный тариф, а не «trial». "
             "Амстердам подключается первым, а серверы можно выбирать галочками — можно отметить "
             "несколько, и клиент переберёт их по порядку.")

def app_link(device_tok: str = "") -> str:
    """Deep-link на наш Android-клиент: открывает приложение и привязывает устройство."""
    if device_tok:
        return f"zdostup://connect?device={device_tok}"
    return "zdostup://connect"

# ID канала для публикации инструкций. Значение по умолчанию — официальный канал.
CHANNEL_ID = os.getenv("CHANNEL_ID", "-1006013074776")
# Каналы, подписка на которые считается бонусом (второй — личный канал сервиса).
CHANNEL_IDS = [c.strip() for c in os.getenv("CHANNEL_IDS", CHANNEL_ID + ",-1005971019585").split(",") if c.strip()]

# Карта «роль канала» -> ID. eng — инженерный канал, svc — канал сервиса.
# Дубли между каналами запрещены: один пост публикуется ровно в один канал.
CHANNEL_MAP = {
    "eng": os.getenv("CHANNEL_ID_ENG", CHANNEL_ID),
    "svc": os.getenv("CHANNEL_ID_SVC", "-1005971019585"),
}

# Глобальный экземпляр бота: используется и в хендлерах, и в веб-эндпоинтах.
bot = Bot(token=BOT_TOKEN) if BOT_TOKEN else None
WEB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web")
DB_PATH = os.getenv("DB_PATH", "vpn.sqlite3")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0") or 0)
SUPPORT_USER = os.getenv("SUPPORT_USER", "")
ADMIN_TOKEN = os.getenv("ADMIN_TOKEN", "")
MAP_PATH = os.getenv("XRAY_MAP_PATH", "xray_clients.json")
TRIAL_HOURS = int(os.getenv("TRIAL_HOURS", "24"))
# Мягкий режим после триала: доступ не обрывается, в приложении показывается реклама.
ADS_ENABLED = os.getenv("ADS_ENABLED", "1") == "1"
AD_FREE_DAYS = int(os.getenv("AD_FREE_DAYS", "4"))
GRACE_DAYS = int(os.getenv("GRACE_DAYS", "30"))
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
NODES_OVERRIDE_PATH = os.getenv("NODES_OVERRIDE_PATH", "/data/nodes_override.json")
ROUTE_HEALTH = {"updated": 0, "rows": {}, "checks": 0}
ROUTE_PROBE_INTERVAL = int(os.getenv("ROUTE_PROBE_INTERVAL", "120"))



def _load_nodes():
    """Ноды = XRAY_NODES из env + перекрытия из файла на volume.

    Файл перекрытий позволяет менять pbk/sid при ротации ключей без
    деплоя и без правки переменной окружения.
    """
    nodes = json.loads(os.environ.get("XRAY_NODES", "[]"))
    try:
        with open(NODES_OVERRIDE_PATH) as f:
            over = json.load(f)
    except Exception:
        over = {}
    if not over:
        return nodes
    out = []
    for n in nodes:
        o = over.get(n.get("name"))
        if o:
            m = dict(n); m.update(o); out.append(m)
        else:
            out.append(n)
    for name, o in over.items():
        if not any(x.get("name") == name for x in nodes):
            out.append(o)
    return out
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
            refunded INTEGER DEFAULT 0, node_pref TEXT DEFAULT '', provisioned INTEGER DEFAULT 0,
            grace_until INTEGER DEFAULT 0)""")
        # миграция: добавить новые колонки в существующую таблицу
        cols = {r[1] for r in c.execute("PRAGMA table_info(users)").fetchall()}
        for name, decl in (("node_pref", "TEXT DEFAULT ''"), ("provisioned", "INTEGER DEFAULT 0"),
                           ("grace_until", "INTEGER DEFAULT 0")):
            if name not in cols:
                try:
                    c.execute(f"ALTER TABLE users ADD COLUMN {name} {decl}")
                    log.info("migrated: added %s to users", name)
                except Exception as e:
                    log.warning("migration %s failed: %s", name, e)
        c.execute("""CREATE TABLE IF NOT EXISTS invoices(
            id INTEGER PRIMARY KEY AUTOINCREMENT, uid INTEGER, plan TEXT,
            stars INTEGER, ts INTEGER, status TEXT)""")
        c.execute("""CREATE TABLE IF NOT EXISTS devices(
            token TEXT PRIMARY KEY, uid INTEGER, created INTEGER)""")
        c.execute("""CREATE TABLE IF NOT EXISTS payments(
            id INTEGER PRIMARY KEY AUTOINCREMENT, uid INTEGER, plan TEXT,
            stars INTEGER, charge_id TEXT, ts INTEGER, status TEXT)""")
        # Очередь публикаций: контент-машина. Один пост — один канал.
        c.execute("""CREATE TABLE IF NOT EXISTS posts(
            id INTEGER PRIMARY KEY AUTOINCREMENT, channel TEXT, text TEXT,
            publish_at INTEGER, status TEXT DEFAULT 'queued',
            published_at INTEGER DEFAULT 0, created INTEGER)""")
        # Атрибуция источников трафика: uid -> код источника из deep-link.
        c.execute("""CREATE TABLE IF NOT EXISTS attrib(
            uid INTEGER PRIMARY KEY, src TEXT, ts INTEGER)""")
        # Промокоды: код -> срок -> лимит применений. Сам код не храним, только хэш.
        c.execute("""CREATE TABLE IF NOT EXISTS promo_codes(
            id INTEGER PRIMARY KEY AUTOINCREMENT, code_hash TEXT UNIQUE,
            ptype TEXT, hours INTEGER, total INTEGER DEFAULT 1, used INTEGER DEFAULT 0,
            expires_at INTEGER DEFAULT 0, note TEXT DEFAULT '', created INTEGER)""")
        # Заказы оплаты в рублях (вне Telegram).
        c.execute("""CREATE TABLE IF NOT EXISTS pay_orders(
            id TEXT PRIMARY KEY, uid INTEGER, plan TEXT, amount INTEGER, days INTEGER,
            email TEXT, status TEXT, provider TEXT, created INTEGER, paid_at INTEGER)""")
        mira_ref.init_db(c)
        c.execute("""CREATE TABLE IF NOT EXISTS promo_used(
            id INTEGER PRIMARY KEY AUTOINCREMENT, code_hash TEXT, uid INTEGER,
            ts INTEGER, UNIQUE(code_hash, uid))""")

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
             f"&host={n.get('sni','')}&mode=auto")
        return f"vless://{uuid_}@{host}:{port}?{q}#{tag}"
    if ntype == "mtproto":
        return f"tg://proxy?server={host}&port={port}&secret={n.get('secret','')}#{tag}"
    return ""


def ordered_nodes(uid):
    """Live routes first, then fallbacks; alternate hosts/transports/ports.

    The server cannot see filtering inside a subscriber's mobile network, so we
    never remove reserve routes permanently. A dead route only moves to the end.
    """
    nodes = list(_load_nodes())
    health = ROUTE_HEALTH.get("rows") or {}
    pref = (get_user(uid).get("node_pref") or "") if uid else ""
    def score(n):
        row = health.get(n.get("name"), {})
        alive = row.get("ok")
        # Unknown is safer than confirmed dead. XHTTP is kept high as a transport fallback.
        dead = 1 if alive is False else 0
        preferred = 0 if pref and n.get("name") == pref and not dead else 1
        transport = {"reality": 0, "xhttp": 1, "mtproto": 2}.get(n.get("type"), 3)
        latency = row.get("ms") if row.get("ms") is not None else 9999
        return (dead, preferred, transport, latency)
    ranked = sorted(nodes, key=score)
    # Interleave host/transport groups so adjacent fallbacks don't share one failure mode.
    out=[]; pool=ranked[:]; last=None
    while pool:
        pick=next((i for i,n in enumerate(pool) if (n.get("host"),n.get("type"))!=last),0)
        n=pool.pop(pick);out.append(n);last=(n.get("host"),n.get("type"))
    return out

def build_sub(uid, uuid_, until):
    nodes = ordered_nodes(uid)
    links = []
    for i, n in enumerate(nodes, 1):
        link = node_link(n, uuid_, f"{n.get('name','node')}-{i}")
        if link:
            links.append(link)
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
    # Мягкий режим: доступ продолжается, но в приложении показывается реклама.
    if u.get("grace_until", 0) > now: return "grace", u["grace_until"]
    return "none", 0


def ads_for(u, st):
    """Показывать ли рекламу: да в мягком режиме, нет в первые дни и у оплативших."""
    if not ADS_ENABLED: return False
    return st == "grace"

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
    ok = await xray_admin.apply_client(uuid_)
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
    # Приглашённый получает +1 день сразу. Бонус пригласившему (+7 дней за 3 друзей)
    # начисляется после первой оплаты приглашённого — в on_pay.
    try:
        grant_days(uid, 1)
        log.info("ref bonus +1d to invitee uid=%s inviter=%s", uid, inv)
    except Exception as e:
        log.warning("ref invitee bonus failed: %s", e)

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
    res = await asyncio.gather(*[probe_node(n.get("host"), int(n.get("port", 443))) for n in _load_nodes()])
    rows = []
    for n, ms in zip(_load_nodes(), res):
        rows.append({"name": n.get("name"), "host": n.get("host"), "ms": round(ms) if ms else None})
    rows.sort(key=lambda r: (r["ms"] is None, r["ms"] if r["ms"] is not None else 0))
    return rows

# ---------------- Тексты ----------------
HELLO = ("<b>Защищённый доступ</b>\n\n"
         "Персональное шифрованное подключение к серверам сервиса: стабильный "
         "защищённый канал в сетях, где обычный мобильный интернет работает плохо.\n\n"
         "• Оплата в Telegram Stars, без карт\n"
         "• Установка за минуту, без регистрации\n"
         f"• Бесплатный триал {TRIAL_HOURS} ч ({TRIAL_GB} ГБ)\n\n"
         "Нажмите «Попробовать», чтобы начать.")

def kb_plans(uid=None):
    rows = [[InlineKeyboardButton(text=f"{name} — {stars} ⭐", callback_data=f"pay:{k}")]
            for k, (stars, _, name) in PLANS.items()]
    rows.append([InlineKeyboardButton(text="🎁 Попробовать бесплатно", callback_data="trial")])
    rows.append([InlineKeyboardButton(text="💳 Оплатить картой (₽)", url=f"https://{SUB_HOST}/pay?uid={uid or ''}")])
    rows.append([InlineKeyboardButton(text="📖 Как подключить (без Telegram)", url=f"https://{SUB_HOST}/?uid={uid or ''}"),
                 InlineKeyboardButton(text="⚡ Скорость серверов", callback_data="speed")])
    # Персональная ссылка: метка пригласившего, чтобы переход засчитался.
    invite_url = mira_ref.mira_link()
    try:
        if uid:
            invite_url = mira_ref.personal_link(uid)
    except Exception:
        pass
    rows.append([InlineKeyboardButton(text="🤖 Mira — бонус %d дн." % mira_ref.MIRA_BONUS_DAYS,
                                     url=invite_url)])
    rows.append([InlineKeyboardButton(text="🧾 Чек (НПД)", callback_data="receipt"),
                 InlineKeyboardButton(text="📄 Оферта и правила", url=f"https://{SUB_HOST}/terms")])
    return InlineKeyboardMarkup(inline_keyboard=rows)

# ---------------- Роутер ----------------
router = Router()

@router.message(Command("start"))
async def cmd_start(message, command: CommandObject):
    payload = (command.args or "").strip()
    if payload: register_ref(message.from_user.id, payload)
    # Атрибуция: код источника трафика из deep-link (?start=src_xxx).
    src = parse_src(payload)
    if src:
        try:
            with db() as c:
                c.execute("INSERT OR REPLACE INTO attrib(uid, src, ts) VALUES(?,?,?)",
                          (message.from_user.id, src, int(time.time())))
        except Exception as e:
            log.warning("attrib write failed: %s", e)
    # Партнёрка Mira: приход по ссылке mira_<uid> -> учёт перехода + бонусные дни.
    if mira_ref.is_mira_payload(payload):
        src = mira_ref.mira_src_uid(payload)
        if src and src != message.from_user.id:
            try:
                with db() as c:
                    if mira_ref.already_attributed(c, message.from_user.id):
                        log.info("mira attrib already counted uid=%s", message.from_user.id)
                    else:
                        mira_ref.record_attrib(c, message.from_user.id, src)
                        # Дни — пригласившему (он привёл человека), приглашённому — 1 день.
                        grant_days(src, mira_ref.MIRA_BONUS_DAYS)
                        grant_days(message.from_user.id, mira_ref.MIRA_INVITEE_DAYS)
                        log.info("mira attrib uid=%s src=%s inviter +%sd, invitee +%sd",
                                 message.from_user.id, src, mira_ref.MIRA_BONUS_DAYS,
                                 mira_ref.MIRA_INVITEE_DAYS)
            except Exception as e:
                log.warning("mira attrib failed: %s", e)
    # Deep-link из Mini App: «Купить подписку» -> сразу счёт на выбранный тариф
    if payload.startswith("buy_"):
        plan = payload[4:].split("_")[0]
        if plan in PLANS:
            await send_plan_invoice(message.from_user.id, plan, message)
            return
    await message.answer(HELLO, parse_mode=ParseMode.HTML, reply_markup=kb_plans(message.from_user.id))


async def send_plan_invoice(uid, plan, message, bot: Bot = None):
    """Выставляет счёт Stars за тариф. Общая точка для кнопок и deep-link."""
    stars, days, name = PLANS[plan]
    now = int(time.time())
    with db() as c:
        recent = c.execute(
            "SELECT ts FROM payments WHERE uid=? AND plan=? AND status='paid' AND ts>?",
            (uid, plan, now - 1800)).fetchone()
        pending = c.execute(
            "SELECT ts FROM invoices WHERE uid=? AND plan=? AND status='sent' AND ts>?",
            (uid, plan, now - 600)).fetchone()
    if recent:
        u = get_user(uid)
        await message.answer("Этот тариф уже оплачен — второй счёт выставлять не буду.\n\n"
                             "Подписка:\n<code>{}</code>".format(sub_url(u["uuid"])), parse_mode=ParseMode.HTML)
        return
    if pending:
        await message.answer("Счёт на этот тариф уже выставлен и ждёт оплаты. Проверьте сообщения с оплатой.")
        return
    with db() as c:
        c.execute("INSERT INTO invoices(uid,plan,stars,ts,status) VALUES(?,?,?,?,?)",
                  (uid, plan, stars, now, "sent"))
    b = bot or globals().get("bot")
    await b.send_invoice(
        chat_id=uid,
        title=name,
        description=f"Доступ {name} к защищённому каналу",
        payload=f"vpn_{plan}_{uid}",
        provider_token="",
        currency="XTR",
        prices=[LabeledPrice(label=f"{name} доступа", amount=stars)],
    )

RUB_PER_STAR = float(os.getenv("RUB_PER_STAR", "1.2"))  # курс Stars -> рубль для чека НПД


async def cb_receipt_simple(message, bot: Bot):
    """Заявка на чек НПД: уходит администратору, чек формируется вручную."""
    uid = message.from_user.id
    u = get_user(uid)
    st, until = state_of(u)
    if st == "none":
        await message.answer("Сначала нужна оплата — заявка на чек появится после оплаты тарифа.",
                             parse_mode=ParseMode.HTML); return
    with db() as c:
        rows = c.execute("SELECT plan, stars, ts FROM payments WHERE uid=? AND status='paid' "
                         "ORDER BY ts DESC LIMIT 10", (uid,)).fetchall()
    if not rows:
        await message.answer("Оплат пока не было — заявка на чек появится после оплаты тарифа.",
                             parse_mode=ParseMode.HTML); return
    total_stars = sum(r["stars"] for r in rows)
    total_rub = total_stars * RUB_PER_STAR
    plan = rows[0]["plan"]
    await bot.send_message(ADMIN_ID, (
        "<b>Заявка на чек НПД</b>\n"
        f"Telegram ID: {uid}\n"
        f"Плательщик: {u.get('name') or '—'}\n"
        f"Тариф: {plan}\n"
        f"Сумма: {total_stars} ⭐ = {total_rub:.2f} ₽\n"
        f"Оплат: {len(rows)}\n"
        f"Период до: {time.strftime('%d.%m.%Y', time.localtime(until))}\n\n"
        f"Чек формируется через «Мой налог» на ИНН исполнителя. Статус: в работе."),
        parse_mode=ParseMode.HTML)
    await message.answer("Заявка на чек отправлена. Чек (НПД) будет выдан в поддержку.",
                         parse_mode=ParseMode.HTML)


@router.callback_query(F.data == "support")
async def cb_support(call):
    """Кнопка поддержки: ведёт в чат саппорта и в лид-магнит с разбором."""
    await call.answer()
    su = SUPPORT_USER or os.getenv("BOT_USERNAME", "zashishchenny_dostup_bot")
    await call.message.answer(
        "<b>Поддержка</b>\n\n"
        "Напишите, что произошло: устройство, сеть (Wi-Fi или мобильная), "
        "во сколько и что показывает приложение.\n\n"
        f"Чат поддержки: @{su}\n\n"
        "Пока ждёте — памятка «значок горит, а трафика нет»: /lead diagnostics",
        parse_mode=ParseMode.HTML)


@router.callback_query(F.data == "receipt")
async def cb_receipt(call, bot: Bot):
    await call.answer("Заявка отправлена")
    await cb_receipt_simple(call.message, bot)


@router.message(Command("receipt"))
async def cmd_receipt(message, bot: Bot):
    """Заявка на чек НПД."""
    await cb_receipt_simple(message, bot)


@router.message(Command("my"))
async def cmd_my(message):
    u = get_user(message.from_user.id)
    st, until = state_of(u)
    if st == "none":
        u = get_user(message.from_user.id)
        was_trial = bool(u.get("trial_used"))
        head = ("Пробный период завершён — доступ отключён.\n\n"
                if was_trial else "Доступа пока нет.\n\n")
        await message.answer(head + "Продлите доступ — подписка и маршруты остаются теми же.",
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
             InlineKeyboardButton(text="🧾 Чек (НПД)", callback_data="receipt")],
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
    cur = (get_user(message.from_user.id).get("node_pref") or "")
    tail = ("\n\nБыстрее всего отвечает: <b>" + html.escape(best) + "</b>.\n"
            "Замер идёт с сервера, поэтому отклик у вас может отличаться.\n"
            "Чтобы закрепить этот маршрут: /node " + best)
    if cur:
        tail += "\nСейчас закреплён: <b>" + html.escape(cur) + "</b>"
    await message.answer("Задержка до серверов:\n" + "\n".join(lines) + tail,
                         parse_mode=ParseMode.HTML)

@router.message(Command("status"))
async def cmd_status(message):
    """Статус маршрутов + готовые ссылки + подсказка про конфликт VPN."""
    u = get_user(message.from_user.id)
    rows = await rank_nodes()
    alive = [r for r in rows if r.get("ms") is not None]
    if not alive:
        await message.answer("Маршруты временно не отвечают на замер. Уже проверяем.")
        return
    nodes = ordered_nodes(message.from_user.id)
    best = alive[0]
    lines = [f"Сервис работает. Лучший маршрут: <b>{html.escape(str(best.get('name')))}</b> — {best['ms']} мс",
             f"Всего маршрутов: {len(rows)}, живых: {len(alive)}"]
    links = []
    for n in nodes[:3]:
        l = node_link(n, u["uuid"], str(n.get("name")))
        if l: links.append((str(n.get("name")), l))
    if links:
        lines.append("\n<b>Готовые ссылки (нажми и вставь в клиент):</b>")
        for name, l in links:
            lines.append(f"• {html.escape(name)}\n<code>{html.escape(l)}</code>")
    lines.append("\n<b>Важно:</b> выключите другие VPN (ProtonVPN и т.п.) — два VPN одновременно не работают, "
                 "и трафик пойдёт мимо нашего сервера.")
    lines.append("Порядок: включите VPN в клиенте → дождитесь статуса «подключено» → потом открывайте Telegram.")
    await message.answer("\n".join(lines), parse_mode=ParseMode.HTML,
                         disable_web_page_preview=True)


@router.message(Command("connect"))
async def cmd_connect(message):
    """Готовая ссылка на лучший маршрут + кнопка импорта в клиент."""
    u = get_user(message.from_user.id)
    st, until = state_of(u)
    if st == "none":
        await message.answer("Доступа пока нет. Нажмите «Попробовать» или выберите тариф.",
                             parse_mode=ParseMode.HTML, reply_markup=kb_plans(message.from_user.id)); return
    nodes = ordered_nodes(message.from_user.id)
    rows = {r.get("name"): r for r in await rank_nodes()}
    nodes.sort(key=lambda n: (rows.get(n.get("name"), {}).get("ms") or 9999))
    n = nodes[0]
    link = node_link(n, u["uuid"], str(n.get("name")))
    ms = rows.get(n.get("name"), {}).get("ms")
    sub = sub_url(u["uuid"])
    await message.answer(
        f"<b>Подключение в одно касание</b>\n\n"
        f"Маршрут: <b>{html.escape(str(n.get('name')))}</b>{(' — ' + str(ms) + ' мс') if ms else ''}\n\n"
        f"<code>{html.escape(link)}</code>\n\n"
        "Если в клиенте есть «Импорт подписки из ссылки» — используйте её, в ней все маршруты:\n"
        f"<code>{html.escape(sub)}</code>\n\n"
        "<b>Перед включением выключите ProtonVPN и другие VPN</b> — иначе трафик пойдёт мимо.",
        parse_mode=ParseMode.HTML, disable_web_page_preview=True,
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🚀 Открыть в клиенте", url=f"https://{SUB_HOST}/open-client?uid={u['uuid']}&url={sub}")],
        ]))


@router.message(Command("device"))
async def cmd_device(message):
    """Привязать наш Android-клиент к аккаунту одним нажатием."""
    tok = device_token(message.from_user.id)
    cfg_url = f"https://{SUB_HOST}/api/client-config?device={tok}"
    await message.answer(
        "<b>Наш клиент для Android</b>\n\n"
        "Установите APK, затем нажмите «Открыть и привязать». Приложение получит конфигурацию, "
        "само проверит маршруты и выберет рабочий.\n\n"
        f"Резервная ссылка конфигурации:\n<code>{cfg_url}</code>",
        parse_mode=ParseMode.HTML, disable_web_page_preview=True,
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="📥 Скачать APK", url=f"https://{SUB_HOST}/download")],
            [InlineKeyboardButton(text="🛡 Открыть и привязать", url=f"https://{SUB_HOST}/open-app?device={tok}")],
            [InlineKeyboardButton(text="🌐 Другие устройства", url=f"https://{SUB_HOST}/open-client?uid={message.from_user.id}")],
        ]))

@router.message(Command("payments"))
async def cmd_payments(message, bot: Bot):
    """Админ-сводка по оплатам и клиентам."""
    if message.from_user.id != ADMIN_ID:
        await message.answer("Недостаточно прав."); return
    with db() as c:
        paid = c.execute("SELECT COUNT(*) n, COALESCE(SUM(stars),0) s FROM payments WHERE status='paid'").fetchone()
        ref = c.execute("SELECT COUNT(*) n, COALESCE(SUM(stars),0) s FROM payments WHERE status='refunded'").fetchone()
        usr = c.execute("SELECT COUNT(*) n FROM users").fetchone()
        act = c.execute("SELECT COUNT(*) n FROM users WHERE sub_until>?", (int(time.time()),)).fetchone()
    await message.answer(
        "Оплаты: <b>{}</b> на <b>{}</b> ⭐\nВозвраты: {} на {} ⭐\nПользователей: {} (с активной подпиской: {})"
        .format(paid["n"], paid["s"], ref["n"], ref["s"], usr["n"], act["n"]),
        parse_mode=ParseMode.HTML)

@router.message(Command("boost"))
async def cmd_boost(message, bot: Bot):
    """Режим стабильного подключения: короткая инструкция + состояние маршрутов."""
    rows = await rank_nodes()
    alive = [r for r in rows if r.get("ms") is not None]
    if alive:
        head = "Ближайший маршрут: <b>{}</b> — {} мс".format(html.escape(alive[0]["name"]), alive[0]["ms"])
        if len(alive) > 1:
            head += "\nРезерв: <b>{}</b> — {} мс".format(html.escape(alive[1]["name"]), alive[1]["ms"])
    else:
        head = "Маршруты временно не отвечают на замер — это не значит, что сервис упал."
    await message.answer(
        "<b>Стабильное подключение</b>\n\n"
        "1. Добавьте подписку в VPN-клиент (один раз).\n"
        "2. При плохой мобильной сети сначала включите VPN-клиент.\n"
        "3. Дождитесь подключения и только потом открывайте Telegram.\n\n"
        + head +
        "\n\nЕсли Telegram не открывается — импортируйте конфиг по прямой HTTPS-ссылке:\n<code>{}</code>"
        .format(sub_url(get_user(message.from_user.id)["uuid"])),
        parse_mode=ParseMode.HTML)

@router.message(Command("node"))
async def cmd_node(message, command: CommandObject):
    arg = (command.args or "").strip()
    names = [n.get("name") for n in _load_nodes()]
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
    # Триальная воронка: сразу показываем тарифы. Раньше после триала кнопок
    # покупки не было вообще — шаг к оплате терялся, отсюда 0 оплат.
    plan_kb = []
    for k, (stars, days, name) in PLANS.items():
        plan_kb.append([InlineKeyboardButton(text=f"{name} — {stars} ⭐", callback_data=f"pay:{k}")])
    plan_kb.append([
        InlineKeyboardButton(text="🚀 Открыть в клиенте", url=f"https://{SUB_HOST}/open-client?uid={u['uuid']}&url={sub_url(u['uuid'])}"),
        InlineKeyboardButton(text="⚡ Проверить скорость", callback_data="speed"),
    ])
    plan_kb.append([
        InlineKeyboardButton(text="📖 Инструкция (без Telegram)", url=f"https://{SUB_HOST}/?uid={u['uuid']}"),
        InlineKeyboardButton(text="🛟 Поддержка", callback_data="support"),
    ])
    await call.message.answer(
        "<b>Готово — доступ активирован</b>\n"
        "Подписка:\n<code>" + sub_url(u["uuid"]) + "</code>\n\n"
        f"Пробный период: {TRIAL_HOURS} ч ({TRIAL_GB} ГБ).\n\n"
        "<b>Android</b> — Happ или v2rayNG: «Подписки» → «+» → вставить ссылку\n"
        "<b>iOS</b> — Streisand: добавить подписку\n"
        "<b>Windows/Mac</b> — NekoBox / ClashMeta: «Подписки»\n\n"
        "Триал закончится — доступ пропадёт. Продлить можно прямо здесь:",
        parse_mode=ParseMode.HTML,
        reply_markup=InlineKeyboardMarkup(inline_keyboard=plan_kb))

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
    uid = call.from_user.id
    now = int(time.time())
    # Защита от двойной оплаты: если по этому тарифу уже платили в последние 30 минут —
    # не выставляем новый счёт, а показываем уже действующий доступ.
    with db() as c:
        recent = c.execute(
            "SELECT ts FROM payments WHERE uid=? AND plan=? AND status='paid' AND ts>?",
            (uid, plan, now - 1800)).fetchone()
        pending = c.execute(
            "SELECT ts FROM invoices WHERE uid=? AND plan=? AND status='sent' AND ts>?",
            (uid, plan, now - 600)).fetchone()
    if recent:
        u = get_user(uid)
        await call.answer("Уже оплачено", show_alert=True)
        await call.message.answer(
            "Этот тариф уже оплачен — второй счёт выставлять не буду, чтобы не было двойного списания.\n\n"
            "Подписка:\n<code>{}</code>".format(sub_url(u["uuid"])),
            parse_mode=ParseMode.HTML)
        return
    if pending:
        await call.answer("Счёт уже выставлен", show_alert=True)
        await call.message.answer(
            "Счёт на этот тариф уже выставлен и ждёт оплаты. Проверьте сообщения с оплатой — "
            "повторный счёт создавать не буду, чтобы не было двойного списания.")
        return
    await call.answer()
    await send_plan_invoice(call.from_user.id, plan, call.message, bot)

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
        c.execute("UPDATE invoices SET status='paid' WHERE uid=? AND plan=? AND status='sent'",
                  (uid, plan))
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

@router.message(Command("paylist"))
async def cmd_paylist(message):
    """Админ: заказы в рублях — свежие сверху."""
    if message.from_user.id != ADMIN_ID:
        await message.answer("Недостаточно прав."); return
    with db() as c:
        rows = c.execute(
            "SELECT id, uid, plan, amount, days, status, created FROM pay_orders "
            "ORDER BY created DESC LIMIT 20").fetchall()
    if not rows:
        await message.answer("Заказов пока нет."); return
    lines = ["<b>Заказы в рублях</b>"]
    for r in rows:
        st = {"created": "ожидает оплаты", "pending": "ожидает оплаты",
              "paid": "оплачен"}.get(r["status"], r["status"])
        lines.append("• %s · %s ₽ · %s дн · <code>%s</code> · %s" % (
            r["id"], r["amount"], r["days"], r["uid"], st))
    lines.append("\nПодтвердить: <code>/payok ord_x</code>")
    await message.answer("\n".join(lines), parse_mode=ParseMode.HTML)


@router.message(Command("payok"))
async def cmd_payok(message):
    """Админ: подтвердить оплату рублями вручную и выдать доступ."""
    if message.from_user.id != ADMIN_ID:
        await message.answer("Недостаточно прав."); return
    parts = (message.text or "").split()
    if len(parts) < 2:
        await message.answer("Формат: /payok <order_id>"); return
    oid = parts[1].strip()
    with db() as c:
        ok, msg, row = ruble_pay.confirm_order(c, oid, "manual")
        if not ok:
            await message.answer("Заказ не найден."); return
        uid = row["uid"]; days = row["days"]
        until = grant_days(uid, days)
        try:
            await provision(uid)
        except Exception as e:
            log.warning("payok provision failed uid=%s: %s", uid, e)
    b = globals().get("bot")
    if b is not None:
        try:
            await b.send_message(uid,
                "✅ <b>Оплата получена</b>\n\nТариф: %s дней. Доступ до: %s\n\n"
                "Подписка и конфиги:\n<code>%s</code>" % (
                    days, time.strftime("%d.%m.%Y", time.localtime(until)), sub_url(get_user(uid)["uuid"])),
                parse_mode=ParseMode.HTML)
        except Exception as e:
            log.warning("payok notify failed uid=%s: %s", uid, e)
    await message.answer("Оплата подтверждена, доступ выдан.")


@router.message(Command("promogen"))
async def cmd_promogen(message):
    """Админ: сгенерировать промокоды. /promogen <тип> <количество> [срок_жизни_ч]"""
    if message.from_user.id != ADMIN_ID:
        await message.answer("Недостаточно прав."); return
    parts = (message.text or "").split()
    ptype = parts[1] if len(parts) > 1 else "d7"
    if ptype not in promo_codes.PROMO_TYPES:
        await message.answer("Типы: " + ", ".join(promo_codes.PROMO_TYPES.keys())); return
    cnt = int(parts[2]) if len(parts) > 2 else 1
    cnt = max(1, min(cnt, 50))
    ttl = int(parts[3]) if len(parts) > 3 else 0
    hours, total, label = promo_codes.PROMO_TYPES[ptype]
    made = []
    with db() as c:
        for _ in range(cnt):
            code, _id = promo_codes.make_promo(c, ptype=ptype, total=total, expires_in=ttl)
            made.append(code)
    await message.answer(
        "<b>Промокоды готовы</b>\n\n" + "\n".join(made) +
        f"\n\nТип: {label}. Применений на код: {total}." +
        (f" Срок жизни кода: {ttl} ч." if ttl else " Код бессрочный."),
        parse_mode=ParseMode.HTML)


@router.message(Command("promolist"))
async def cmd_promolist(message):
    """Админ: сводка по промокодам — сколько выдано, активировано."""
    if message.from_user.id != ADMIN_ID:
        await message.answer("Недостаточно прав."); return
    with db() as c:
        rows = c.execute(
            "SELECT ptype, COUNT(*) n, SUM(used) u, SUM(total) t FROM promo_codes "
            "GROUP BY ptype").fetchall()
        total_codes = c.execute("SELECT COUNT(*) n FROM promo_codes").fetchone()["n"]
        red = c.execute("SELECT COUNT(*) n FROM promo_used").fetchone()["n"]
    lines = ["<b>Промокоды</b>", f"Всего кодов: {total_codes}. Активаций: {red}.", ""]
    for r in rows:
        label = promo_codes.PROMO_TYPES.get(r["ptype"], (0, 0, r["ptype"]))[2]
        lines.append("• %s — кодов %d, использовано %s из %s" % (label, r["n"], r["u"] or 0, r["t"] or 0))
    await message.answer("\n".join(lines), parse_mode=ParseMode.HTML)


@router.message(Command("plan"))
async def cmd_plan(message):
    """Админ: план внешнего трафика — площадки и готовые тексты."""
    if message.from_user.id != ADMIN_ID:
        await message.answer("Недостаточно прав."); return
    lines = ["<b>Площадки внешнего трафика</b>"]
    for p in external.PLATFORMS:
        lines.append("• %s (tier %d) — %s" % (p["name"], p["tier"], ", ".join(p["topics"][:3])))
    lines.append("\n<b>Шаблоны экспертных ответов</b>")
    for t in external.ANSWER_TEMPLATES:
        lines.append("• %s — %s" % (t["id"], ", ".join(t["match"][:3])))
    lines.append("\n<b>Готовые посты</b>")
    for t in external.POST_TEMPLATES:
        lines.append("• %s" % t["id"])
    lines.append("\nВсе тексты проходят стоп-лист: /plan_text <id>")
    await message.answer("\n".join(lines), parse_mode=ParseMode.HTML)


@router.message(Command("plan_text"))
async def cmd_plan_text(message):
    """Админ: выдать текст внешнего поста или шаблона ответа."""
    if message.from_user.id != ADMIN_ID:
        await message.answer("Недостаточно прав."); return
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) < 2:
        await message.answer("Формат: /plan_text <id>"); return
    key = parts[1].strip()
    text = None
    for t in external.POST_TEMPLATES:
        if t["id"] == key:
            text = t["text"]; break
    if text is None:
        for t in external.ANSWER_TEMPLATES:
            if t["id"] == key:
                text = t["text"]; break
    if text is None:
        await message.answer("Не найдено. Список: /plan"); return
    ok, reason = safe_text(text)
    if not ok:
        await message.answer("Заблокировано стоп-листом: %s" % reason); return
    await message.answer(text, parse_mode=ParseMode.HTML, disable_web_page_preview=True)


@router.message(Command("match"))
async def cmd_match(message):
    """Подобрать шаблон экспертного ответа под текст вопроса."""
    if message.from_user.id != ADMIN_ID:
        await message.answer("Недостаточно прав."); return
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) < 2:
        await message.answer("Формат: /match <текст вопроса>"); return
    t = external.match_template(parts[1])
    if not t:
        await message.answer("Подходящего шаблона нет — отвечаем по существу без шаблона."); return
    ok, reason = safe_text(t["text"])
    if not ok:
        await message.answer("Заблокировано стоп-листом: %s" % reason); return
    await message.answer(t["text"], parse_mode=ParseMode.HTML, disable_web_page_preview=True)


@router.message(Command("post"))
async def cmd_post(message):
    """Админ: опубликовать текст в канал сервиса. /post <текст>"""
    if message.from_user.id != ADMIN_ID:
        await message.answer("Недостаточно прав."); return
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) < 2:
        await message.answer("Формат: /post <текст>"); return
    ok, reason = safe_text(parts[1])
    if not ok:
        await message.answer(f"Публикация заблокирована: {reason}.\n"
                             "Сформулируйте текст без запрещённых обещаний.")
        return
    try:
        await bot.send_message(int(CHANNEL_ID), parts[1], parse_mode=ParseMode.HTML,
                               disable_web_page_preview=True)
        await message.answer("Опубликовано в канале.")
    except Exception as e:
        await message.answer(f"Не удалось опубликовать: {e}")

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


@router.message(Command("lead"))
async def cmd_lead(message):
    """Выдаёт полезную памятку. Каждая памятка помечена своим кодом источника."""
    args = (message.text or "").split(maxsplit=1)
    key = args[1].strip() if len(args) > 1 else ""
    if key not in LEAD_MAGNETS:
        await message.answer(
            "Доступные памятки: " + ", ".join(LEAD_MAGNETS.keys()) + "\n"
            "Формат: /lead <код>", parse_mode=ParseMode.HTML)
        return
    text = lead_text(key)
    if not text:
        await message.answer("Памятка временно недоступна.")
        return
    src = LEAD_SRC.get(key, "src_lead")
    botname = os.getenv("BOT_USERNAME", "vpn_bot")
    await message.answer(text + "\n\nСсылка для перехода: https://t.me/%s?start=%s" % (botname, src),
                         parse_mode=ParseMode.HTML)


@router.message(Command("ref"))
async def cmd_ref(message):
    u = get_user(message.from_user.id)
    link = f"https://t.me/{os.getenv('BOT_USERNAME','vpn_bot')}?start=ref_{message.from_user.id}"
    invited = u.get("invited", 0) or 0
    earned = (invited // 3) * 7
    pending = 3 - (invited % 3)
    await message.answer(
        f"Ваша ссылка для друзей:\n<code>{link}</code>\n\n"
        f"Приглашено: {invited}. Начислено бонусом: {earned} дней. "
        f"До следующего бонуса: {pending} приглашённых.\n\n"
        f"Друг тоже получает +1 день при переходе по ссылке.",
        parse_mode=ParseMode.HTML)

@router.message(Command("mira"))
async def cmd_mira(message):
    """Партнёрка Mira: ссылка + бонусные дни VPN за переход."""
    text = mira_ref.MIRA_TEXT.format(link=mira_ref.mira_link(),
                                      days=mira_ref.MIRA_BONUS_DAYS,
                                      invitee=mira_ref.MIRA_INVITEE_DAYS,
                                      invite=mira_ref.personal_link(message.from_user.id))
    ok, _ = safe_text(text)
    if not ok:
        text = ("<b>Mira — ИИ-ассистент проекта</b>\n\n"
                "Ваша ссылка: <code>%s</code>\n\n"
                "Бонус: %d дня дополнительного доступа к VPN за переход по ссылке."
                % (mira_ref.mira_link(), mira_ref.MIRA_BONUS_DAYS))
    await message.answer(text, parse_mode=ParseMode.HTML,
                         disable_web_page_preview=True)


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
        "Profile-Update-Interval": "2",
        "Cache-Control": "no-store, max-age=0",
    })

async def health(request):
    return web.json_response({"ok": True, "host": SUB_HOST, "nodes": len(_load_nodes()),
                              "db_path": DB_PATH, "map_path": MAP_PATH,
                              "cleanup": CLEANUP_STATE, "watch": WATCH_STATE,
        "routes": {"updated": ROUTE_HEALTH.get("updated"), "checks": ROUTE_HEALTH.get("checks"),
                   "live": sum(1 for x in (ROUTE_HEALTH.get("rows") or {}).values() if x.get("ok")),
                   "total": len(ROUTE_HEALTH.get("rows") or {})}})


def plan_of(uid):
    """Текущий тариф: последняя оплата, иначе бессрочный, иначе пробный."""
    # Бессрочный доступ (sub_until далеко за годом) - это не пробный:
    # клиент показывает тариф в профиле, и там не должно быть слова trial.
    try:
        u = get_user(uid)
        if u.get("sub_until", 0) > int(time.time()) + 365 * 86400:
            return "permanent"
    except Exception:
        pass
    with db() as c:
        r = c.execute("SELECT plan FROM payments WHERE uid=? AND status='paid' ORDER BY id DESC LIMIT 1", (uid,)).fetchone()
        if r and r["plan"]:
            return str(r["plan"])
        r2 = c.execute("SELECT plan FROM invoices WHERE uid=? ORDER BY id DESC LIMIT 1", (uid,)).fetchone()
        if r2 and r2["plan"]:
            return str(r2["plan"])
    return "trial"

def routes_info():
    """Список маршрутов для клиента: имя, тип, задержка, признак живости.

    Клиент показывает их в ручном выборе сервера. Порядок совпадает с
    ordered_nodes без uid: сервер отдаёт весь набор, а клиент выбирает.
    """
    health = ROUTE_HEALTH.get("rows") or {}
    out = []
    for n in _load_nodes():
        name = str(n.get("name") or n.get("host") or "")
        if not name:
            continue
        row = health.get(name) or {}
        out.append({
            "name": name,
            "type": n.get("type", "reality"),
            "host": n.get("host", ""),
            "port": int(n.get("port", 443)),
            "ms": row.get("ms"),
            "ok": bool(row.get("ok")),
        })
    out.sort(key=lambda r: (not r["ok"], r["ms"] if r["ms"] is not None else 99999, r["name"]))
    return out

def route_ping(name):
    h = ROUTE_HEALTH.get("rows") or {}
    row = h.get(name) or {}
    return row.get("ms") or 0

# ---------------- Привязка устройств (для своего клиента) ----------------
def device_token(uid):
    """Возвращает (создаёт) токен устройства пользователя."""
    with db() as c:
        r = c.execute("SELECT token FROM devices WHERE uid=? ORDER BY created DESC LIMIT 1", (uid,)).fetchone()
        if r:
            return r["token"]
        token = uuid.uuid4().hex
        c.execute("INSERT INTO devices(token, uid, created) VALUES(?,?,?)", (token, uid, int(time.time())))
        return token

def uid_by_device(token):
    with db() as c:
        r = c.execute("SELECT uid FROM devices WHERE token=?", (token,)).fetchone()
        return r["uid"] if r else None

def best_reality_node(uid):
    """Лучший Reality-маршрут по живой задержке."""
    nodes = [n for n in ordered_nodes(uid) if n.get("type") == "reality" and n.get("pbk")]
    health = ROUTE_HEALTH.get("rows") or {}
    nodes.sort(key=lambda n: (health.get(n.get("name"), {}).get("ms") or 9999))
    return nodes[0] if nodes else None

def _client_outbounds(nodes, uuid_):
    """Аутбаунды для клиента: Reality-маршруты + XHTTP-резерв.

    Каждому маршруту — свой тег, чтобы балансировщик переключал их.
    MTProto в Xray не выражается, он остаётся только в подписке для
    внешних клиентов.
    """
    outs = []
    for i, n in enumerate(nodes):
        ntype = n.get("type", "reality")
        host = n.get("host", "")
        if not host:
            continue
        port = int(n.get("port", 443))
        if ntype == "reality" and n.get("pbk"):
            outs.append({
                "tag": "proxy-%d" % i,
                "protocol": "vless",
                "settings": {"vnext": [{
                    "address": host,
                    "port": port,
                    # flow НЕ выставляем: лёгкое ядро клиента
                    # (AndroidLibXrayLite) flow не поддерживает, и сервер
                    # с flow отклоняет рукопожатие — туннель поднимается
                    # и сразу отваливается.
                    "users": [{"id": uuid_, "encryption": "none"}],
                }]},
                "streamSettings": {
                    # В новом Xray транспорт называется "raw", но ядро клиента
                    # знает только "tcp" (json:"tcp" в libgojni.so, json:"raw"
                    # отсутствует) — с "raw" клиент роняет туннель.
                    "network": "tcp",
                    "security": "reality",
                    "realitySettings": {
                        "serverName": n.get("sni", ""),
                        "fingerprint": "chrome",
                        "publicKey": n.get("pbk", ""),
                        "shortId": n.get("sid", ""),
                        "spiderX": "/",
                    },
                },
            })
        elif ntype == "xhttp":
            sni = n.get("sni", "") or host
            outs.append({
                "tag": "proxy-%d" % i,
                "protocol": "vless",
                "settings": {"vnext": [{
                    "address": host,
                    "port": port,
                    "users": [{"id": uuid_, "encryption": "none"}],
                }]},
                "streamSettings": {
                    "network": "xhttp",
                    "security": "tls",
                    "tlsSettings": {
                        "serverName": sni,
                        "fingerprint": "chrome",
                        "alpn": ["h2", "http/1.1"],
                    },
                    "xhttpSettings": {
                        "path": n.get("path", "/ray"),
                        "host": sni,
                        "mode": "auto",
                    },
                },
            })
    return outs


def build_xray_config(uid, uuid_, route=None):
    """Готовый конфиг Xray для нашего клиента.

    Важно: в клиенте стоит лёгкое ядро (AndroidLibXrayLite), где нет
    observatory/balancer. Если отдать конфиг с балансировщиком, маршрут
    не разрешается — трафик не идёт, хотя значок VPN горит. Поэтому
    конфиг всегда содержит ОДИН маршрут, а переключение делает клиент:
    он перебирает маршруты по списку routes и берёт тот, который заработал.
    """
    # Клиент умеет только vless/reality: в лёгком ядре (AndroidLibXrayLite)
    # нет транспорта xhttp, поэтому такой маршрут клиент не поднимет и
    # зависнет без трафика. Раньше xhttp попадал в общий список ротации,
    # и клиент упирался в него при переборе. Отдаём клиенту только
    # reality-маршруты; xhttp и mtproto остаются в подписке для внешних клиентов.
    nodes = [n for n in ordered_nodes(uid)
             if n.get("type") == "reality" and n.get("pbk")]
    if not nodes:
        return None, None, []
    routes = [str(n.get("name")) for n in nodes]
    chosen = None
    if route:
        chosen = next((n for n in nodes if str(n.get("name")) == route), None)
        if chosen is None and route:
            # Маршрут серверу известен, но клиент его не поддерживает
            # (xhttp/mtproto) — молча берём рабочий reality, а не ошибку.
            log.info("client route %s unsupported for app client, fallback", route)
    if chosen is None:
        chosen = best_reality_node(uid) or nodes[0]
    outs = _client_outbounds([chosen], uuid_)
    if not outs:
        return None, None, routes
    name = str(chosen.get("name"))
    cfg = {
        "log": {"loglevel": "warning"},
        "inbounds": [{
            "tag": "tun",
            "protocol": "tun",
            # gateway обязан совпадать с адресом, который Android назначает
            # интерфейсу в VpnService (10.10.0.2/30), иначе ядро не берёт fd
            # и трафик не идёт.
            "settings": {"name": "tun0", "mtu": 1280, "gateway": ["10.10.0.1/30"]},
        }],
        "outbounds": outs + [
            {"tag": "direct", "protocol": "freedom", "settings": {}},
            {"tag": "block", "protocol": "blackhole", "settings": {}},
        ],
        # Никаких balancers: первый аутбаунд = маршрут по умолчанию.
        "routing": {
            "domainStrategy": "AsIs",
            "rules": [
                {"type": "field", "inboundTag": ["tun"], "outboundTag": outs[0]["tag"]},
            ],
        },
    }
    return cfg, name, routes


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
<p class="lead">Персональное шифрованное подключение к серверам сервиса. Оплата в Telegram Stars.</p>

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
<h2>Если соединение нестабильно</h2>
<p>Клиент умеет <b>автоматически менять сервер</b>: замер задержки до всех узлов идёт в фоне.</p>
<ul>
<li>В боте: <code>/speed</code> — текущие задержки, <code>/node &lt;имя&gt;</code> — закрепить сервер.</li>
<li>В клиенте включите «авто-выбор сервера» — тогда при обрыве соединение переключится на резервный узел.</li>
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

<p class="foot">Канал с новостями и инструкциями: <a href="__CHANNEL__" target="_blank">@zashishchenny_dostup_official</a><br>
Документы: <a href="/offer">оферта</a> · <a href="/privacy">политика данных</a> · <a href="/aup">правила использования</a> · <a href="/refund">возврат</a> · <a href="/support">поддержка</a> · <a href="/reqs">реквизиты</a></p>
</div></body></html>"""

DOC_PAGES = {
    "privacy": ("Политика обработки персональных данных", "Какие данные обрабатывает сервис и как их удалить.", '<div class="card"><h2>1. Какие данные обрабатываются</h2><ul>\n<li>Идентификатор Telegram (Telegram ID), имя пользователя при наличии.</li>\n<li>Идентификатор подключения (device token) и технический идентификатор установки.</li>\n<li>Даты начала и окончания оплаченного периода, тариф, сумма оплаты в Stars.</li>\n<li>Обезличенная техническая статистика подключений: время, узел, результат.</li>\n</ul></div>\n<div class="card"><h2>2. Цели обработки</h2><ul>\n<li>Выдача и сопровождение доступа к сервису.</li>\n<li>Обработка оплаты, возвратов и выдача чека.</li>\n<li>Техническая поддержка и диагностика качества соединения.</li>\n</ul></div>\n<div class="card"><h2>3. Содержимое трафика</h2><p>Содержимое передаваемых данных, посещаемые сайты, сообщения и содержимое файлов не просматриваются, не логируются и не сохраняются. Обрабатываются только технические метаданные соединения, необходимые для маршрутизации.</p></div>\n<div class="card"><h2>4. Передача третьим лицам</h2><p>Данные не продаются и не передаются третьим лицам, кроме случаев, предусмотренных законом, а также инфраструктурным поставщикам в объёме, необходимом для работы сервиса (хостинг, платёжная система Telegram).</p></div>\n<div class="card"><h2>5. Сроки хранения</h2><ul>\n<li>Данные о платежах — в течение сроков, установленных законодательством о бухгалтерском и налоговом учёте.</li>\n<li>Технические идентификаторы подключения — до момента удаления учётной записи или 12 месяцев после последней активности.</li>\n<li>Журналы обращений в поддержку — до 12 месяцев.</li></ul></div>\n<div class="card"><h2>6. Права пользователя</h2><p>Пользователь вправе запросить сведения об обработке, потребовать удаления данных, отозвать согласие на рассылки, а также отказаться от договора с возвратом. Запросы направляются через бот в разделе поддержки.</p></div>\n<div class="card"><h2>7. Согласие на рассылки</h2><p>Информационные сообщения о состоянии сервиса и новых версиях клиента приходят по подписке в канале. Персональные рекламные рассылки не используются. Согласие на любые отдельные рассылки запрашивается явно и отзывается в любой момент.</p></div>\n<div class="card"><h2>8. Изменения</h2><p>Новая редакция публикуется по этой ссылке и действует с момента публикации. Продолжение использования сервиса означает согласие с новой редакцией.</p></div>\n<small>Редакция от 4 декабря 2026 г.</small>'),
    "aup": ("Правила допустимого использования", "Условия использования сервиса.", '<div class="card"><h2>1. Назначение сервиса</h2><p>Сервис предоставляет персональное шифрованное подключение к серверам оператора для защиты трафика в публичных сетях.</p></div>\n<div class="card"><h2>2. Запрещённые действия</h2><ul>\n<li>Использование сервиса для любых противоправных действий.</li>\n<li>Распространение нелегального контента, спама, фишинга и вредоносного кода.</li>\n<li>Передача ссылки-подписки и учётных данных третьим лицам.</li>\n<li>Сканирование, автоматизированные атаки, деанонимизация и создание нагрузки сверх обычного использования.</li>\n<li>Обход ограничений, установленных оператором связи или владельцами сетей и сервисов.</li>\n<li>Перепродажа, переуступка и публикация доступа.</li>\n<li>Использование сервиса для автоматизированных систем и массовых рассылок.</li>\n</ul></div>\n<div class="card"><h2>3. Ограничение скорости</h2><p>Скорость ограничена в рамках тарифа. Оператор вправе снизить скорость или приостановить доступ при устойчивом превышении лимита и характерных признаках злоупотребления.</p></div>\n<div class="card"><h2>4. Ограничение ответственности</h2><p>Оператор не отвечает за убытки, возникшие в результате использования сервиса, включая недоступность отдельных ресурсов и изменения сетевой инфраструктуры.</p></div>\n<div class="card"><h2>5. Правоприменение</h2><p>Правила действуют в отношении всех пользователей сервиса и являются обязательными. Нарушение правил является основанием для прекращения доступа без возврата оплаченного периода, а также для обращения в правоохранительные органы в случаях, предусмотренных законом.</p></div>\n<small>Редакция от 4 декабря 2026 г.</small>'),
    "refund": ("Условия возврата", "Когда и как возвращается оплата.", '<div class="card"><h2>Когда возвращается оплата</h2><ul>\n<li>Если технически невозможно предоставить доступ по причинам оператора — возвращается неиспользованный период пропорционально остатку.</li>\n<li>Если доступ не был выдан (не выдана ссылка-подписка, не активирован клиент) — возвращается полная сумма.</li>\n<li>В течение 7 дней с первой оплаты доступен возврат Stars по команде в боте. Возврат означает отзыв доступа.</li>\n<li>Возврат производится тем же способом, которым была совершена оплата, — на баланс Telegram в Stars.</li>\n</ul></div>\n<div class="card"><h2>Как оформить</h2><p>Команда <code>/refund</code> в боте. Обращения принимаются в течение 24 часов с момента оплаты и в течение 7 дней с первой оплаты. В обращении укажите тариф и дату оплаты — бот подставит данные сам.</p></div>\n<div class="card"><h2>Чеки</h2><p>Оператор применяет режим НПД (налог на профессиональный доход). Чек формируется по запросу в поддержку и выдаётся на тот же Telegram-аккаунт, с которого произведена оплата.</p></div>\n<div class="card"><h2>Сроки</h2><p>Возврат Stars обрабатывается автоматически в течение 24 часов с момента обращения. Вопросы по уже возвращённым платежам — через поддержку в боте.</p></div>\n<small>Редакция от 4 декабря 2026 г.</small>'),
    "support": ("Поддержка", "Как обратиться и что приложить.", '<div class="card"><h2>Как обратиться</h2><p>Команда <code>/support</code> в боте @zashishchenny_dostup_bot. Ответ приходит в тот же чат.</p></div>\n<div class="card"><h2>Частые вопросы</h2><ul>\n<li><b>Не подключается</b> — выполните «Проверить» в приложении, вкладка «Утилиты», и пришлите результат.</li>\n<li><b>Ошибка «Нет связи с сервером: timeout»</b> — это мобильная сеть, а не сервис: клиент повторяет запрос автоматически, повторите через минуту или смените сеть.</li>\n<li><b>Одновременно с другим VPN</b> — Android разрешает только один VPN: отключите Proton VPN и другие клиенты.</li>\n<li><b>Не открывается Telegram</b> — сначала включите подключение в приложении, затем открывайте Telegram.</li>\n<li><b>Пропал доступ</b> — команда <code>/my</code> показывает текущий период и статус.</li>\n<li><b>Возврат</b> — команда <code>/refund</code>, условия на странице возврата.</li>\n</ul></div>\n<div class="card"><h2>Что приложить к обращению</h2><ul>\n<li>Текст ошибки из приложения.</li>\n<li>Результат команды <code>/status</code> в боте.</li>\n<li>Текст команды <code>/speed</code> — со списком задержек до узлов.</li>\n</ul><p>Не присылайте пароли, коды и содержимое ваших переписок — оператор их не запрашивает.</p></div>\n<small>Редакция от 4 декабря 2026 г.</small>'),
    "reqs": ("Реквизиты исполнителя", "Кто оказывает услугу и как с ним связаться.", '<div class="card"><h2>Исполнитель</h2><p>__OPERATOR__</p><p>Режим налогообложения: НПД (налог на профессиональный доход). ИНН: __INN__</p></div>\n<div class="card"><h2>Связь</h2><p>Поддержка — через бот @zashishchenny_dostup_bot (команда /support). Официальный канал — @zashishchenny_dostup_official.</p></div>\n<div class="card"><h2>Документы сервиса</h2><ul>\n<li><a href="/offer">Оферта и правила использования</a></li>\n<li><a href="/privacy">Политика обработки персональных данных</a></li>\n<li><a href="/aup">Правила допустимого использования</a></li>\n<li><a href="/refund">Условия возврата</a></li>\n<li><a href="/support">Поддержка</a></li>\n<li><a href="/status">Состояние серверов</a></li>\n</ul></div>\n<small>Редакция от 4 декабря 2026 г.</small>'),
}

DOC_CSS = '<style>\n:root{--bg:#0f1115;--fg:#e8eaed;--mut:#9aa0a6;--acc:#4f8cff;--card:#171a21}\n*{box-sizing:border-box}\nbody{margin:0;background:var(--bg);color:var(--fg);font:16px/1.6 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif}\n.wrap{max-width:680px;margin:0 auto;padding:28px 20px 64px}\nh1{font-size:25px;margin:0 0 6px}.lead{color:var(--mut);margin:0 0 22px}\n.card{background:var(--card);border:1px solid #232733;border-radius:14px;padding:18px;margin:0 0 14px}\n.card h2{font-size:17px;margin:0 0 8px}\n.card p{margin:0 0 10px;color:#c6cad1;font-size:15px}\n.card ul,.card ol{margin:6px 0;padding-left:20px;color:#c6cad1;font-size:15px}\n.card li{margin:4px 0}\na{color:var(--acc)}.btn{display:block;text-align:center;background:var(--acc);color:#fff;text-decoration:none;padding:13px;border-radius:11px;margin:12px 0 0;font-weight:600}\nsmall{color:var(--mut)}\n</style>'


def doc_page_html(title, lead, body):
    """Единый шаблон страницы документа (политика, AUP, возврат, поддержка, реквизиты)."""
    return ('<!doctype html><html lang="ru"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>' + title + ' — Защищённый доступ</title>' + DOC_CSS +
            '</head><body><div class="wrap">'
            '<h1>' + title + '</h1><p class="lead">' + lead + '</p>' + body +
            '<a class="btn" href="https://t.me/zashishchenny_dostup_bot">К боту</a>'
            '</div></body></html>')


OPERATOR_NAME = os.getenv("OPERATOR_NAME", "Самозанятый исполнитель")
OPERATOR_INN = os.getenv("OPERATOR_INN", "указан в боте")


def _doc_page(key):
    title, lead, body = DOC_PAGES[key]
    body = (body.replace("__OPERATOR__", OPERATOR_NAME)
                .replace("__INN__", OPERATOR_INN))
    return doc_page_html(title, lead, body)


async def doc_privacy(request):
    return web.Response(text=_doc_page("privacy"), content_type="text/html")


async def doc_aup(request):
    return web.Response(text=_doc_page("aup"), content_type="text/html")


async def doc_refund(request):
    return web.Response(text=_doc_page("refund"), content_type="text/html")


async def doc_support(request):
    return web.Response(text=_doc_page("support"), content_type="text/html")


async def doc_reqs(request):
    return web.Response(text=_doc_page("reqs"), content_type="text/html")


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
<title>Подключение в одно нажатие — Защищённый доступ</title>
<style>
:root{--bg:#0f1115;--fg:#e8eaed;--mut:#9aa0a6;--acc:#4f8cff;--card:#171a21;--ok:#3ddc97}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.6 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif}
.wrap{max-width:600px;margin:0;padding:28px 20px 72px}
h1{font-size:25px;margin:0 0 6px;letter-spacing:-.3px}
.lead{color:var(--mut);margin:0 0 22px}
.card{background:var(--card);border:1px solid #232733;border-radius:16px;padding:18px;margin:0 0 14px}
.card h2{font-size:17px;margin:0 0 4px}
.card p{margin:0 0 12px;color:var(--mut);font-size:14.5px}
.btn{display:block;text-align:center;background:var(--acc);color:#fff;text-decoration:none;padding:15px;border-radius:12px;margin:0 0 10px;font-weight:600;font-size:16px}
.btn.ghost{background:#232733}
.btn.ok{background:var(--ok);color:#06251a}
code{background:#0b0d11;padding:4px 8px;border-radius:6px;font-size:13px;word-break:break-all;display:inline-block}
.steps{counter-reset:s;list-style:none;padding:0;margin:0}
.steps li{counter-increment:s;position:relative;padding-left:34px;margin:0 0 10px;font-size:15px}
.steps li:before{content:counter(s);position:absolute;left:0;top:1px;width:24px;height:24px;border-radius:50%;background:var(--acc);color:#fff;font-size:13px;display:flex;align-items:center;justify-content:center;font-weight:700}
.note{font-size:13.5px;color:var(--mut)}
hr{border:0;border-top:1px solid #232733;margin:16px 0}
.store{display:inline-block;margin:4px 8px 4px 0;background:#232733;color:var(--fg);text-decoration:none;padding:9px 14px;border-radius:10px;font-size:14px}
</style></head><body><div class="wrap">
<h1>Сначала приложение — потом интернет</h1>
<p class="lead">Установите отдельный VPN-клиент, импортируйте подписку и включите защищённое подключение. Трафик приложений пойдёт через серверы сервиса.</p>

<div class="card" id="own-android">
<h2>1. Android: наш клиент</h2>
<p>В нём уже встроены автоматическая проверка и выбор рабочего маршрута. Ничего импортировать вручную не нужно.</p>
<a class="btn ok" href="/download">Скачать «Защищённый доступ» 1.0.9</a>
</div>
<div class="card">
<h2>Другие устройства</h2>
<p>Для iPhone и резервного подключения выберите совместимый клиент:</p>
<div id="stores"></div>
</div>

<div class="card">
<h2>2. Импортируйте подписку</h2>
<p>Подписка откроется в приложении уже с нашим сервером. Останется подтвердить подключение.</p>
<a class="btn ok" id="tap" href="#">Подключить</a>
<a class="btn ghost" id="alt" href="#">Другой клиент / вставить вручную</a>
<p class="note" id="hint"></p>
</div>

<div class="card">
<h2>Если ничего не открылось</h2>
<p>Скопируйте прямую ссылку и вставьте в клиент в разделе &laquo;Подписки&raquo; &rarr; &laquo;+&raquo; &rarr; &laquo;По ссылке&raquo;:</p>
<code id="sub"></code>
<p style="margin-top:12px" class="note">Ссылка работает и без Telegram &mdash; это обычный HTTPS-адрес.</p>
</div>

<div class="card">
<h2>Порядок действий</h2>
<ol class="steps">
<li>Включите VPN в приложении и дождитесь соединения.</li>
<li>Только после этого открывайте Telegram &mdash; так снимается &laquo;замкнутый круг&raquo;, когда без VPN Telegram не грузится.</li>
<li>В подписке есть разные серверы, порты и протоколы. Если один маршрут ограничен сетью, выберите следующий доступный в клиенте.</li>
</ol>
<hr>
<p class="note">Состояние серверов и задержку можно проверить командой /status в боте. Оплата &mdash; Telegram Stars, без банковских карт.</p>
</div>

<script>
var SUB=SUBURL;
var UA=navigator.userAgent.toLowerCase();
var isIOS=/iphone|ipad|ipod/.test(UA)||(/macintosh/.test(UA)&&navigator.maxTouchPoints>1);
var isAndroid=/android/.test(UA);
var enc=encodeURIComponent;
var links=[
 {n:"v2rayNG",p:"android",scheme:"v2rayng://install-sub/?url="+enc(SUB)+"%23"+enc("Защищённый доступ"),store:"https://github.com/2dust/v2rayNG/releases"},
 {n:"Happ",p:"android",scheme:"happ://add/"+SUB,store:"https://github.com/happ-proxy/happ-android/releases"},
 {n:"Karing",p:"android",scheme:"karing://import-config?url="+enc(SUB)+"%23"+enc("Защищённый доступ"),store:"https://play.google.com/store/apps/details?id=me.zhanghai.android.files"},
 {n:"Hiddify",p:"android",scheme:"hiddify://import/"+enc(SUB)+"%23"+enc("Защищённый доступ"),store:"https://play.google.com/store/apps/details?id=ir.towera.marzban"},
 {n:"NekoBox",p:"android",scheme:"sn://subscription?url="+enc(SUB)+"&name="+enc("Защищённый доступ"),store:""},
 {n:"sing-box",p:"android",scheme:"sing-box://import-remote-profile?url="+enc(SUB)+"%23"+enc("Защищённый доступ"),store:""},
 {n:"Streisand",p:"ios",scheme:"streisand://import/"+enc(SUB)+"%23"+enc("Защищённый доступ"),store:"https://apps.apple.com/app/streisand/id6458534992"},
 {n:"V2Box",p:"ios",scheme:"v2box://install-sub?url="+enc(SUB)+"&name="+enc("Защищённый доступ")+"&lock=true",store:"https://apps.apple.com/app/v2box/id1585116522"},
 {n:"Happ",p:"ios",scheme:"happ://add/"+SUB,store:"https://apps.apple.com/app/happ/id1446620672"},
 {n:"sing-box",p:"ios",scheme:"sing-box://import-remote-profile?url="+enc(SUB)+"%23"+enc("Защищённый доступ"),store:""},
 {n:"Karing",p:"ios",scheme:"karing://import-config?url="+enc(SUB)+"%23"+enc("Защищённый доступ"),store:"https://apps.apple.com/app/karing/id1467744283"}
];
var pref=isIOS?"ios":(isAndroid?"android":"");
var cands=links.filter(function(x){return x.p===pref;});
if(!cands.length)cands=links.filter(function(x){return x.p==="ios";});
var primary=cands[0];
var others=links.filter(function(x){return x!==primary;});
var tap=document.getElementById("tap");
tap.href=primary.scheme;
tap.textContent="Подключить в "+primary.n;
document.getElementById("hint").textContent=isIOS?"На iPhone откроется приложение и спросит подтверждение.":(isAndroid?"На Android откроется приложение с готовой подпиской.":"Откроется приложение по умолчанию.");
var st=document.getElementById("stores");
var seen={};
cands.concat(others).forEach(function(x){
 if(seen[x.n])return;seen[x.n]=1;
 if(!x.store)return;
 var a=document.createElement("a");a.className="store";a.href=x.store;a.target="_blank";a.rel="noopener";
 a.textContent=x.n+" \u00b7 "+(x.p==="ios"?"iOS":(x.p==="android"?"Android":"\u041f\u041a"));
 st.appendChild(a);
});
document.getElementById("alt").href=others.length?others[0].scheme:SUB;
document.getElementById("hint").textContent+=" Если страница покажет «Файл не найден» — клиент не установлен: скачайте его кнопкой выше, потом нажмите «Подключить» ещё раз.";
document.getElementById("sub").textContent=SUB;
</script>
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
    import json as _json
    html = (OPEN_CLIENT_HTML
            .replace("SUBURL", _json.dumps(url))
            .replace("__SUB__", url)
            .replace("__SUBALT__", f"happ://add/{url}"))
    return web.Response(text=html, content_type="text/html")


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
</ul></div>

<div class="card"><h2>4. Обязанности Заказчика</h2>
<ul>
<li>Не использовать сервис для противоправных действий и для распространения запрещённого контента.</li>
<li>Не передавать учётные данные и ссылки-подписки третьим лицам.</li>
<li>Не предпринимать действий по деанонимизации, сканированию и нагрузке на серверы сверх обычного использования.</li>
<li>Обеспечить собственную безопасность устройства и не публиковать персональные данные при обращении в поддержку.</li>
</ul></div>

<div class="card"><h2>5. Возврат</h2>
<p>Если подключение технически невозможно по причинам на стороне Исполнителя, Заказчик вправе запросить возврат неиспользованного периода пропорционально. Обращения принимаются в боте в разделе поддержки в течение 24 часов с момента обнаружения неисправности. Возвраты Stars оформляются через Telegram Fragment.</p></div>

<div class="card"><h2>6. Ограничение ответственности</h2>
<p>Исполнитель не гарантирует бесперебойной работы сервиса, включая перебои у хостинг-провайдера, изменения сетевой инфраструктуры и ограничения на стороне Заказчика. Исполнитель не отвечает за убытки, возникшие из-за использования или невозможности использования сервиса.</p></div>

<div class="card"><h2>7. Данные</h2>
<p>Бот хранит: Telegram ID, идентификатор подключения, дату начала и окончания подписки, суммы оплат, реферальный код. Эти данные не передаются третьим лицам, кроме случаев, предусмотренных законом, и не используются для рассылок. Подписку можно удалить командой в поддержке.</p></div>

<div class="card"><h2>8. Изменение условий</h2>
<p>Исполнитель вправе изменить условия. Новая редакция публикуется по этой ссылке и действует с момента публикации. Продолжая пользоваться сервисом, Заказчик подтверждает согласие с новой редакцией.</p></div>

<div class="card"><h2>9. Разрешение споров</h2>
<p>Споры решаются в досудебном порядке в переписке с Исполнителем. Применяется право Российской Федерации.</p></div>

<a class="btn" href="https://t.me/zashishchenny_dostup_bot">К боту</a>
<div class="card"><h2>10. Документы сервиса</h2><ul>
<li><a href="/privacy">Политика обработки персональных данных</a></li>
<li><a href="/aup">Правила допустимого использования</a></li>
<li><a href="/refund">Условия возврата</a></li>
<li><a href="/support">Поддержка</a></li>
<li><a href="/reqs">Реквизиты исполнителя</a></li>
</ul></div>
<small>Редакция от 4 декабря 2026 г. Исполнитель: самозанятый, НПД, чек выдаётся по запросу в поддержку.</small>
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
.emergency{background:linear-gradient(135deg,#172338,#162b27);border:1px solid #2b5b50;border-radius:16px;padding:18px;margin:0 0 18px}
.emergency h2{font-size:18px;margin:0 0 6px}.emergency p{color:#c6cad1;font-size:14px;margin:0 0 12px}
.actions{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.buy{display:inline-block;margin-top:8px;background:var(--acc);color:#fff;text-decoration:none;padding:9px 14px;border-radius:10px;font-size:14px;font-weight:600}.btn{display:block;text-align:center;background:var(--acc);color:#fff;text-decoration:none;padding:12px;border-radius:11px;font-weight:700}.btn.secondary{background:#253143}.status{color:#9fe3c7;font-size:13px;margin-top:10px}
a{color:var(--acc)}
</style></head><body><div class="wrap">
<h1>Доступ</h1>
<p class="lead">Оплата Telegram Stars. Подписка начинается сразу после оплаты.</p>
<div class="emergency">
<h2>Стабильное подключение</h2>
<p>Если мобильная сеть нестабильна, сначала включите защищённое соединение в VPN-клиенте, затем откройте Telegram. Сервис не усиливает радиосигнал, но автоматически выдаёт основной и резервные маршруты.</p>
<div class="actions"><a class="btn" href="/download">Скачать Android</a><a class="btn secondary" href="https://t.me/zashishchenny_dostup_bot?start=device">Привязать клиент</a></div>
<div class="status" id="node-status">Проверяю доступность маршрутов…</div>
</div>
__PLANS__
<p class="note">Тарифы продлеваются на срок покупки. Возврат Stars — 7 дней, если доступ не выдан.
Оферта и правила: <a href="/terms">/terms</a>.</p>
</div><script>
fetch('/api/speed').then(r=>r.json()).then(d=>{const a=(d.nodes||[]).filter(x=>x.ms!==null);document.getElementById('node-status').textContent=a.length?'Доступно маршрутов: '+a.length+'. Лучший сейчас: '+a[0].name+' — '+a[0].ms+' мс.':'Статус маршрутов уточняется.'}).catch(()=>{document.getElementById('node-status').textContent='Маршруты работают; замер временно недоступен.'});
</script></body></html>"""


def mini_app_page(request):
    """Mini App: список тарифов. Оплата идёт кнопками в боте (deep-link)."""
    rows = []
    for key, (stars, days, name) in PLANS.items():
        rows.append(
            f'<div class="card"><div><div class="p">{html.escape(name)}</div>'
            f'<div class="d">Полный доступ, все ноды</div>'
            f'<a class="buy" href="https://t.me/{BOT_USERNAME or "zashishchenny_dostup_bot"}?start=buy_{key}">'
            f'Купить подписку</a></div>'
            f'<div><div class="price">\u2b50 {stars}</div>'
            f'<div class="stars">{days} дн.</div></div></div>')
    page = MINI_APP_HTML.replace("__PLANS__", "\n".join(rows))
    return web.Response(text=page, content_type="text/html")


OPEN_APP_HTML = """<!doctype html>
<html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Открываем приложение — Защищённый доступ</title>
<style>
:root{--bg:#0f1115;--fg:#e8eaed;--mut:#9aa0a6;--acc:#4f8cff;--card:#171a21}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.6 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif}
.wrap{max-width:520px;margin:0 auto;padding:28px 20px 64px;text-align:center}
h1{font-size:24px;margin:0 0 8px}.lead{color:var(--mut);margin:0 0 22px}
.card{background:var(--card);border:1px solid #232733;border-radius:14px;padding:20px}
a.btn{display:block;text-align:center;background:var(--acc);color:#fff;text-decoration:none;padding:14px;border-radius:12px;font-weight:700;margin:10px 0}
a.ghost{background:#232733;color:var(--fg);font-weight:500}
.note{font-size:13.5px;color:var(--mut);margin-top:18px}
</style></head><body><div class="wrap">
<h1>Открываем приложение</h1>
<p class="lead">Если ничего не открылось — скачайте клиент и откройте его вручную.</p>
<div class="card">
<a class="btn" id="go" href="#">Открыть приложение</a>
<a class="btn ghost" id="dl" href="#">Скачать APK для Android</a>
<p class="note">Приложение само подключит устройство к вашему Telegram-аккаунту.</p>
</div>
<p class="note">На iPhone и на компьютере используйте клиент со страницы подключения.</p>
</div><script>
var DEEP="__DEEP__",DL="__DL__";
document.getElementById("go").href=DEEP;
document.getElementById("dl").href=DL;
setTimeout(function(){location.href=DEEP;},600);
</script></body></html>"""


async def open_app_page(request):
    """Страница-мост: открыть наш Android-клиент (deep-link) или скачать APK."""
    tok = request.query.get("device", "").strip()
    deep = app_link(tok)
    html = (OPEN_APP_HTML
            .replace("__DEEP__", json.dumps(deep))
            .replace("__DL__", json.dumps(APK_URL)))
    return web.Response(text=html, content_type="text/html")


async def download_apk(request):
    """Постоянная ссылка на скачивание Android-клиента."""
    return web.Response(status=302, headers={"Location": APK_URL,
                                            "Cache-Control": "no-store"})


PAY_HTML = """<!doctype html><html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Оплата — Защищённый доступ</title>
<style>
 body{margin:0;font:16px/1.5 -apple-system,Segoe UI,Roboto,sans-serif;background:#07121A;color:#E8F1F5}
 .wrap{max-width:520px;margin:0 auto;padding:28px 20px}
 h1{font-size:24px;margin:0 0 6px}
 .sub{color:#8FA7B3;margin:0 0 24px;font-size:14px}
 .card{background:#0E1E29;border-radius:14px;padding:18px;margin-bottom:12px}
 .plan{display:flex;justify-content:space-between;align-items:center;padding:14px 4px;border-bottom:1px solid #1B3040}
 .plan:last-child{border-bottom:0}
 .nm{font-weight:600}
 .ds{color:#8FA7B3;font-size:13px}
 .pr{font-size:18px;font-weight:700;color:#4FD1C5}
 button{width:100%;background:#4FD1C5;color:#07121A;border:0;border-radius:12px;padding:15px;font-size:16px;font-weight:700;margin-top:8px;cursor:pointer}
 .tg{display:block;text-align:center;color:#4FD1C5;text-decoration:none;margin-top:18px;font-size:14px}
 .note{color:#6E8794;font-size:12px;margin-top:20px;line-height:1.6}
 input{width:100%;box-sizing:border-box;background:#0A1822;border:1px solid #1B3040;color:#E8F1F5;border-radius:10px;padding:13px;font-size:15px;margin-top:8px}
</style></head><body><div class="wrap">
<h1>Оплата подписки</h1>
<p class="sub">Оплата картой или через СБП. Доступ выдаётся автоматически сразу после оплаты.</p>
<div class="card" id="plans"></div>
<input type="email" id="email" placeholder="Email для чека (необязательно)">
<button onclick="go()">Оплатить</button>
<a class="tg" href="__BOT__">Оплатить в Telegram Stars</a>
<p class="note">Нажимая «Оплатить», вы соглашаетесь с условиями оказания услуги и политикой конфиденциальности.<br>
Оплата в рублях поступает напрямую продавцу; чек самозанятого выдаётся по запросу.</p>
</div>
<script>
const PLANS=[__PLAN_ROWS__];
const UID=__UID__;
window.__plan=PLANS[0].id;
document.getElementById('plans').innerHTML=PLANS.map(p=>
 `<div class="plan"><div><div class="nm">${p.name}</div><div class="ds">${p.days} дней доступа</div></div>`+
 `<div class="pr">${p.price} ₽</div></div>`).join('');
async function go(){
 const btn=document.querySelector('button'); btn.textContent='Создаём заказ…'; btn.disabled=true;
 try{
  const r=await fetch('/api/pay/create',{method:'POST',headers:{'Content-Type':'application/json'},
   body:JSON.stringify({uid:UID,plan:window.__plan,email:document.getElementById('email').value})});
  const j=await r.json();
  if(j.pay_url){location.href=j.pay_url;return;}
  if(j.order){location.href='/pay/done?order='+encodeURIComponent(j.order);return;}
  alert(j.error||'Не удалось создать заказ');
 }catch(e){alert('Нет связи с сервером');}
 btn.textContent='Оплатить'; btn.disabled=false;
}
document.querySelectorAll('.plan').forEach((el,i)=>el.onclick=()=>{window.__plan=PLANS[i].id;
 document.querySelector('button').textContent='Оплатить '+PLANS[i].price+' ₽';});
</script></body></html>"""

PAY_DONE_HTML = """<!doctype html><html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Заказ — Защищённый доступ</title>
<style>body{margin:0;font:16px/1.6 -apple-system,Segoe UI,Roboto,sans-serif;background:#07121A;color:#E8F1F5;
.wrap{max-width:520px;margin:0 auto;padding:28px 20px}h1{font-size:22px}
.card{background:#0E1E29;border-radius:14px;padding:18px;margin:18px 0}
a{display:block;background:#4FD1C5;color:#07121A;text-decoration:none;text-align:center;border-radius:12px;padding:15px;font-weight:700;margin-top:10px}
.note{color:#8FA7B3;font-size:13px}</style></head><body><div class="wrap">
<h1 id="h">Проверяем оплату…</h1><div class="card" id="c"></div>
<a id="tg" href="__BOT__">Открыть бот и получить доступ</a>
<a id="dl" href="/download" style="background:#1B3040;color:#E8F1F5">Скачать приложение</a>
<p class="note">Доступ начисляется автоматически в течение минуты. Если бот не показал подписку — напишите в поддержку, номер заказа укажите.</p>
</div><script>
const oid=__ORDER__;
async function poll(){const r=await fetch('/api/pay/status?order='+encodeURIComponent(oid));
 const j=await r.json();
 document.getElementById('c').innerHTML='<div>Заказ <b>'+oid+'</b></div><div>Сумма: '+j.amount+' ₽</div><div>Статус: <b>'+j.status+'</b></div>';
 if(j.status==='paid'){document.getElementById('h').textContent='Оплата получена — доступ выдан';return;}
 setTimeout(poll,3000);}
poll();</script></body></html>"""


async def pay_page(request):
    """Страница оплаты в рублях. Доступна всем, кто пришёл с лендинга."""
    rows = []
    for key, (price, days) in ruble_pay.RUB_PLANS.items():
        name = {"1d": "1 день", "7d": "7 дней", "30d": "30 дней",
                "90d": "90 дней", "365d": "365 дней"}.get(key, key)
        rows.append('{"id":"%s","name":"%s","days":%d,"price":%d}' % (key, name, days, price))
    bot_url = "https://t.me/zashishchenny_dostup_bot"
    uid = request.query.get("uid", "0")
    html = (PAY_HTML.replace("__PLAN_ROWS__", ",".join(rows))
                   .replace("__BOT__", bot_url)
                   .replace("__UID__", uid or "0"))
    return web.Response(text=html, content_type="text/html")


async def pay_done_page(request):
    """Страница после оплаты: опрос статуса заказа."""
    oid = request.query.get("order", "")
    bot_url = "https://t.me/zashishchenny_dostup_bot"
    html = PAY_DONE_HTML.replace("__ORDER__", json.dumps(oid)).replace("__BOT__", bot_url)
    return web.Response(text=html, content_type="text/html")


async def pay_create_api(request):
    """POST /api/pay/create — создаёт заказ на оплату в рублях."""
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"ok": False, "error": "bad json"}, status=400)
    uid = int(body.get("uid", 0) or 0)
    plan = str(body.get("plan", ""))
    email = str(body.get("email", "") or "").strip()
    if not uid or not plan:
        return web.json_response({"ok": False, "error": "uid and plan required"}, status=400)
    with db() as c:
        ok, msg, order = ruble_pay.create_order(c, uid, plan, email)
    if not ok:
        return web.json_response({"ok": False, "error": msg}, status=400)
    out = {"ok": True, "order": order["id"], "amount": order["amount"],
           "status": order["status"]}
    if order.get("pay_url"):
        out["pay_url"] = order["pay_url"]
    return web.json_response(out)


async def pay_status_api(request):
    """GET /api/pay/status?order=... — статус заказа."""
    oid = request.query.get("order", "").strip()
    if not oid:
        return web.json_response({"ok": False, "error": "order required"}, status=400)
    with db() as c:
        row = ruble_pay.order_by_id(c, oid)
    if not row:
        return web.json_response({"ok": False, "error": "unknown order"}, status=404)
    return web.json_response({"ok": True, "status": row["status"],
                              "amount": row["amount"], "plan": row["plan"]})


async def pay_webhook_api(request):
    """POST /api/pay/webhook — уведомление провайдера об успешной оплате.

    Подтверждает заказ, продлевает доступ и уведомляет пользователя в боте.
    """
    secret = os.getenv("PAY_WEBHOOK_SECRET", "")
    # Без секрета вебхук закрыт: иначе любой мог создать заказ и сам «подтвердить» оплату.
    import hmac
    if not secret or not hmac.compare_digest(request.headers.get("X-Pay-Secret", ""), secret):
        return web.json_response({"ok": False, "error": "bad secret"}, status=403)
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"ok": False, "error": "bad json"}, status=400)
    meta = body.get("metadata") or {}
    oid = meta.get("order_id") or body.get("order_id") or ""
    status = (body.get("status") or "").lower()
    if not oid:
        return web.json_response({"ok": False, "error": "order_id missing"}, status=400)
    if status not in ("succeeded", "paid", "confirmed", "captured"):
        return web.json_response({"ok": True, "ignored": status})
    with db() as c:
        ok, msg, row = ruble_pay.confirm_order(c, oid, "yookassa")
        if not ok:
            return web.json_response({"ok": False, "error": msg}, status=404)
        uid = row["uid"]
        days = row["days"]
        until = grant_days(uid, days)
        try:
            await provision(uid)
        except Exception as e:
            log.warning("rub pay provision failed uid=%s: %s", uid, e)
    b = globals().get("bot")
    if b is not None:
        try:
            u = get_user(uid)
            await b.send_message(uid,
                "✅ <b>Оплата получена</b>\n\n"
                "Тариф: %s дней. Доступ до: %s\n\n"
                "Подписка и конфиги:\n<code>%s</code>\n\n"
                "Приложение: /download",
                parse_mode=ParseMode.HTML)
        except Exception as e:
            log.warning("rub pay notify failed uid=%s: %s", uid, e)
    return web.json_response({"ok": True, "until": until})


async def terms_page(request):
    return web.Response(text=TERMS_HTML, content_type="text/html")

def admin_ok(request):
    """Доступ только для админа: заголовок X-Admin-Token или uid в query."""
    # Только по секретному токену. Раньше хватало ?uid=<ADMIN_ID> — это публичное число,
    # и любой мог дёрнуть /api/grant, /api/db, /api/purge, /api/refund.
    import hmac
    tok = os.getenv("ADMIN_TOKEN", "")
    if not tok:
        return False
    got = request.headers.get("X-Admin-Token", "") or request.query.get("token", "")
    return bool(got) and hmac.compare_digest(got, tok)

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




async def mark_refunded_api(request):
    """Пометить платёж возвратом, НЕ отнимая доступ (для тестовых оплат)."""
    if not admin_ok(request):
        return web.json_response({"error": "forbidden"}, status=403)
    charge = request.query.get("charge_id", "").strip()
    if not charge:
        return web.json_response({"error": "charge_id required"}, status=403)
    with db() as c:
        row = c.execute("SELECT id FROM payments WHERE charge_id=?", (charge,)).fetchone()
        if not row:
            return web.json_response({"error": "not found"}, status=404)
        c.execute("UPDATE payments SET status='refunded' WHERE id=?", (row["id"],))
        c.execute("UPDATE invoices SET status='refunded' WHERE uid=(SELECT uid FROM payments WHERE id=?) AND plan=(SELECT plan FROM payments WHERE id=?)", (row["id"], row["id"]))
    return web.json_response({"ok": True, "charge_id": charge, "status": "refunded", "access_kept": True})

async def purge_api(request):
    """Удалить запись пользователя и его клиента с нод (ops, для чистки тестовых)."""
    if not admin_ok(request):
        return web.json_response({"error": "forbidden"}, status=403)
    uid = int(request.query.get("uid", "-1"))
    if uid < 0:
        return web.json_response({"error": "uid required"}, status=403)
    u = get_user(uid)
    removed = False
    if u.get("uuid"):
        try:
            removed = await xray_admin.del_client(u["uuid"])
        except Exception as e:
            log.error("purge del_client failed: %s", traceback.format_exc())
    with db() as c:
        c.execute("DELETE FROM users WHERE uid=?", (uid,))
        c.execute("DELETE FROM payments WHERE uid=?", (uid,))
    return web.json_response({"uid": uid, "deleted": True, "client_removed": removed})





async def grant_api(request):
    """Выдать доступ на N дней по Telegram ID (админ).

    uid = Telegram user id — он же ключ в таблице users, поэтому
    другой бот (ПОДТЕКСТ) может вызвать этот эндпоинт по id победителя.
    """
    if not admin_ok(request):
        return web.json_response({"error": "forbidden"}, status=403)
    uid = int(request.query.get("uid", "0") or 0)
    dev = request.query.get("device", "").strip()
    if dev and not uid:
        uid = uid_by_device(dev) or 0
    days = float(request.query.get("days", "1") or 1)
    if uid == 0:
        return web.json_response({"error": "uid or device required"}, status=400)
    note = request.query.get("note", "")[:120]
    get_user(uid)
    prov = await provision(uid)
    until = grant_days(uid, days)
    u = get_user(uid)
    return web.json_response({"ok": True, "uid": uid, "uuid": u.get("uuid"),
                              "sub_until": until, "days": days, "provisioned": prov,
                              "sub_url": sub_url(u.get("uuid", "")), "note": note})

async def nodes_override_api(request):
    """Записать перекрытия нод (ротация ключей) на volume. Только админ."""
    if not admin_ok(request):
        return web.json_response({"error": "forbidden"}, status=403)
    try:
        body = await request.json()
    except Exception:
        body = {}
    over = {}
    if isinstance(body, dict):
        if isinstance(body.get("override"), dict):
            over = body["override"]
        elif isinstance(body.get("nodes"), list):
            over = {n.get("name"): n for n in body["nodes"] if isinstance(n, dict) and n.get("name")}
    if not over:
        return web.json_response({"error": "empty override"}, status=400)
    try:
        with open(NODES_OVERRIDE_PATH, "w") as f:
            json.dump(over, f, indent=2)
    except Exception as e:
        return web.json_response({"error": str(e)[:200]}, status=500)
    return web.json_response({"ok": True, "count": len(over), "nodes_total": len(_load_nodes())})

async def links_check_api(request):
    """Самопроверка подписки: все ссылки на месте, параметры корректны, ноды отвечают."""
    if not admin_ok(request):
        return web.json_response({"error": "forbidden"}, status=403)
    uid = int(request.query.get("uid", "0")) or ADMIN_ID
    u = get_user(uid)
    uuid_ = u.get("uuid")
    rows = []
    ok_count = 0
    for i, n in enumerate(_load_nodes(), 1):
        link = node_link(n, uuid_, f"{n.get('name','node')}-{i}")
        issues = []
        if not link:
            issues.append("empty link")
        else:
            for field in ("host", "port"):
                if not n.get(field):
                    issues.append("no " + field)
            if n.get("type") == "reality" and not (n.get("pbk") and n.get("sid") and n.get("sni")):
                issues.append("reality params incomplete")
            if n.get("type") == "xhttp" and not n.get("path"):
                issues.append("xhttp path missing")
            if n.get("type") == "mtproto" and not n.get("secret"):
                issues.append("mtproto secret missing")
        ms = await probe_node(n.get("host"), int(n.get("port", 443)), timeout=3.0, rounds=1)
        if ms is None:
            issues.append("node unreachable")
        else:
            ok_count += 1
        rows.append({"name": n.get("name"), "type": n.get("type"), "host": n.get("host"),
                     "port": n.get("port"), "ms": round(ms) if ms else None,
                     "ok": not issues, "issues": issues})
    return web.json_response({"uuid": uuid_, "nodes_total": len(_load_nodes()), "reachable": ok_count,
                              "all_ok": ok_count == len(_load_nodes()), "nodes": rows})

def attrib_breakdown(c):
    """Разбивка воронки по источникам трафика: старты, оплаты, выручка."""
    try:
        rows = c.execute("SELECT src, COUNT(*) n FROM attrib GROUP BY src ORDER BY n DESC").fetchall()
    except Exception:
        return []
    out = []
    for r in rows:
        src = r["src"]
        uids = [x[0] for x in c.execute("SELECT uid FROM attrib WHERE src=?", (src,)).fetchall()]
        if not uids:
            continue
        q = ",".join("?" * len(uids))
        paid = c.execute("SELECT COUNT(*) n, COALESCE(SUM(stars),0) s FROM payments "
                         "WHERE status='paid' AND uid IN (%s)" % q, uids).fetchone()
        out.append({"src": src, "starts": r["n"], "paid_count": paid["n"], "paid_stars": paid["s"]})
    return out


def content_stats(c):
    """Счётчики контент-машины: сколько постов в очереди, опубликовано, заблокировано."""
    try:
        q = c.execute("SELECT status, COUNT(*) n FROM posts GROUP BY status").fetchall()
        d = {r["status"]: r["n"] for r in q}
        return {"queued": d.get("queued", 0), "published": d.get("published", 0),
                "blocked": d.get("blocked", 0), "failed": d.get("failed", 0)}
    except Exception:
        return {}


async def analytics_api(request):
    """Сводная аналитика: оплаты, возвраты, удержание, тарифы, стоимость клиента."""
    # Только для админа: сводка по выручке и удержанию не должна быть публичной.
    if not admin_ok(request):
        return web.json_response({"error": "forbidden"}, status=403)
    c = db()
    now = int(time.time())
    day = 86400
    paid = c.execute("SELECT COUNT(*) n, COALESCE(SUM(stars),0) s FROM payments WHERE status='paid'").fetchone()
    ref = c.execute("SELECT COUNT(*) n, COALESCE(SUM(stars),0) s FROM payments WHERE status='refunded'").fetchone()
    pend = c.execute("SELECT COUNT(*) n, COALESCE(SUM(stars),0) s FROM invoices WHERE status='sent'").fetchone()
    last7 = c.execute("SELECT COUNT(*) n, COALESCE(SUM(stars),0) s FROM payments WHERE status='paid' AND ts>=?",
                      (now - 7 * day,)).fetchone()
    last30 = c.execute("SELECT COUNT(*) n, COALESCE(SUM(stars),0) s FROM payments WHERE status='paid' AND ts>=?",
                       (now - 30 * day,)).fetchone()
    by_plan = c.execute("SELECT plan, COUNT(*) n, COALESCE(SUM(stars),0) stars FROM payments "
                        "WHERE status='paid' GROUP BY plan").fetchall()
    users = c.execute("SELECT COUNT(*) n FROM users").fetchone()["n"]
    active = 0
    for row in c.execute("SELECT uid, sub_until FROM users WHERE sub_until > 0").fetchall():
        if (row["sub_until"] or 0) > now:
            active += 1
    trials = c.execute("SELECT COUNT(*) n FROM users WHERE trial_until IS NOT NULL").fetchone()["n"]
    # удержание: из платящих за 30 дней сколько продлились (совершили вторую оплату)
    payers = c.execute("SELECT uid, COUNT(*) n FROM payments WHERE status='paid' GROUP BY uid").fetchall()
    repeat = sum(1 for r in payers if r["n"] > 1)
    gross = last30["s"]
    refunds_ratio = (ref["s"] / paid["s"]) if paid["s"] else 0.0
    return web.json_response({
        "users_total": users,
        "trials": trials,
        "active_subscriptions": active,
        "payments_paid_count": paid["n"],
        "payments_paid_stars": paid["s"],
        "payments_refunded_count": ref["n"],
        "payments_refunded_stars": ref["s"],
        "refund_rate": round(refunds_ratio, 4),
        "pending_invoices_count": pend["n"],
        "pending_invoices_stars": pend["s"],
        "last7_count": last7["n"],
        "last7_stars": last7["s"],
        "last30_count": last30["n"],
        "last30_stars": last30["s"],
        "repeat_payers": repeat,
        "repeat_rate": round(repeat / len(payers), 4) if payers else 0.0,
        "avg_ticket_stars": round(gross / last30["n"], 1) if last30["n"] else 0,
        "ltv_stars_per_payer": round(gross / len(payers), 1) if payers else 0,
        "by_plan": [{"plan": r["plan"], "count": r["n"], "stars": r["stars"]} for r in by_plan],
        "by_source": attrib_breakdown(c),
        "content": content_stats(c),
        "updated": now,
    })


async def payments_api(request):
    """Статистика платежей и состояние клиентов (ops)."""
    if not admin_ok(request):
        return web.json_response({"error": "forbidden"}, status=403)
    now = int(time.time())
    with db() as c:
        total = c.execute("SELECT COUNT(*) n, COALESCE(SUM(stars),0) s FROM payments WHERE status='paid'").fetchone()
        refunds = c.execute("SELECT COUNT(*) n, COALESCE(SUM(stars),0) s FROM payments WHERE status='refunded'").fetchone()
        by_plan = [dict(r) for r in c.execute(
            "SELECT plan, COUNT(*) n, COALESCE(SUM(stars),0) stars FROM payments WHERE status='paid' GROUP BY plan").fetchall()]
        recent = [dict(r) for r in c.execute(
            "SELECT id, uid, plan, stars, ts, status FROM payments ORDER BY ts DESC LIMIT 20").fetchall()]
        users = [dict(r) for r in c.execute(
            "SELECT uid, sub_until, trial_until, trial_used, provisioned, refunded, created, node_pref FROM users ORDER BY created DESC LIMIT 100").fetchall()]
    clients = {}
    try:
        clients = xray_admin._load_map()
    except Exception:
        pass
    return web.json_response({
        "paid_count": total["n"], "paid_stars": total["s"],
        "refunded_count": refunds["n"], "refunded_stars": refunds["s"],
        "by_plan": by_plan, "recent_payments": recent, "users": users,
        "recent_invoices": [dict(r) for r in c.execute(
            "SELECT id, uid, plan, stars, ts, status FROM invoices ORDER BY ts DESC LIMIT 20").fetchall()],
        "clients_on_nodes": len(clients), "now": now,
    })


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
    """Готовность нод: полный список маршрутов + их живое состояние.

    Раньше ответ содержал только те хосты, до которых дошёл SSH-опрос: при
    недоступном SSH список выглядел пустым (2 из 7), хотя маршруты работали.
    Теперь отдаём все маршруты из конфигурации, а SSH-статус накладываем
    сверху; таймаут снижен, чтобы запрос не висел дольше клиентского.
    """
    now = int(time.time())
    cached_ok = now - _nodes_cache["ts"] < 60 and _nodes_cache["rows"]
    ssh_rows = _nodes_cache["rows"] if cached_ok else []
    if not cached_ok:
        try:
            ssh_rows = await asyncio.wait_for(xray_admin.nodes_ready(), timeout=15)
            _nodes_cache.update({"ts": now, "rows": ssh_rows})
        except Exception as e:
            log.warning("nodes_ready failed: %s", e)
            ssh_rows = _nodes_cache["rows"]
            _nodes_cache["ts"] = now
    ssh_by_host = {r.get("host"): r for r in (ssh_rows or [])}
    health = ROUTE_HEALTH.get("rows") or {}
    nodes = []
    for n in _load_nodes():
        name = n.get("name") or n.get("host")
        row = health.get(name) or {}
        s = ssh_by_host.get(n.get("host")) or {}
        nodes.append({
            "name": name,
            "host": n.get("host"),
            "port": int(n.get("port", 443)),
            "type": n.get("type", "reality"),
            "reachable": bool(row.get("ok")) if row.get("ok") is not None else None,
            "ms": row.get("ms"),
            "ssh_active": s.get("active"),
        })
    return web.json_response({
        "nodes": nodes,
        "routes_total": len(nodes),
        "routes_live": sum(1 for n in nodes if n.get("reachable")),
        "updated": ROUTE_HEALTH.get("updated"),
        "cached": cached_ok,
    })

async def speed_api(request):
    """GET /api/speed — задержки до нод; ?download=1 отдаёт тестовый поток для честного замера."""
    if request.query.get("download") == "1":
        size = 1024 * 1024
        try:
            size = int(request.query.get("size", str(size)))
        except Exception:
            pass
        size = max(64 * 1024, min(size, 8 * 1024 * 1024))
        # Случайные байты: сжатие не искажает замер.
        chunk = os.urandom(64 * 1024)
        count = size // len(chunk)

        async def gen():
            for _ in range(count):
                yield chunk

        resp = web.StreamResponse(status=200, headers={
            "Content-Type": "application/octet-stream",
            "Content-Length": str(len(chunk) * count),
            "Cache-Control": "no-store",
        })
        await resp.prepare(request)
        for _ in range(count):
            await resp.write(chunk)
        await resp.write_eof()
        return resp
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


BOOTSTRAP_WINDOW = {}

async def client_bootstrap_api(request):
    """Temporary first-launch access without Telegram (30 minutes, rate-limited by IP)."""
    install = request.query.get("install", "").strip().lower()
    if not re.fullmatch(r"[a-f0-9]{32,64}", install):
        return web.json_response({"ok": False, "error": "bad install id"}, status=400)
    now = int(time.time())
    ip = request.headers.get("X-Forwarded-For", request.remote or "").split(",")[0].strip()
    install_key = ip + ":" + install[:16]
    hits = [t for t in BOOTSTRAP_WINDOW.get(install_key, []) if now - t < 3600]
    ip_hits = [t for t in BOOTSTRAP_WINDOW.get(ip, []) if now - t < 3600]
    # Пользователи мобильных операторов часто делят один внешний IP (CGNAT),
    # поэтому лимитируем отдельно установку и оставляем широкий общий предел по IP.
    if len(hits) >= 8 or len(ip_hits) >= 60:
        return web.json_response({"ok": False, "error": "bootstrap limit"}, status=429)
    hits.append(now); BOOTSTRAP_WINDOW[install_key] = hits
    ip_hits.append(now); BOOTSTRAP_WINDOW[ip] = ip_hits
    uid = -(int(hashlib.sha256(("zd-bootstrap:" + install).encode()).hexdigest()[:14], 16) or 1)
    u = get_user(uid)
    if state_of(u)[0] == "none":
        # Раньше тут стояло 7200 секунд (2 часа): сессия умирала, доступ пропадал,
        # и клиент не умел получить новый ключ. Теперь первичная сессия живёт
        # столько же, сколько обычный пробный период (TRIAL_HOURS).
        set_user(uid, trial_until=now + TRIAL_HOURS * 3600, trial_used=1)
        u = get_user(uid)
    # Клиент обязан быть провижен на нодах: иначе Reality отклонит UUID и трафика не будет,
    # хотя значок VPN на телефоне уже горит.
    try:
        prov = await provision(uid)
    except Exception as e:
        prov = False
        log.error("bootstrap provision failed uid=%s: %s", uid, e)
    if not prov:
        return web.json_response({"ok": False, "error": "route provisioning failed"}, status=503)
    token = device_token(uid)
    cfg, server, routes = build_xray_config(uid, u["uuid"])
    if not cfg:
        return web.json_response({"ok": False, "error": "no route"}, status=503)
    st, until = state_of(u)
    return web.json_response({"ok": True, "bootstrap": True, "config": cfg, "server": server,
                              "routes": routes,
                              "until": until, "uid": uid, "days": 0, "plan": "Первичный доступ",
                              "ping": route_ping(server), "device": token, "uuid": u["uuid"]},
                             headers={"Cache-Control": "no-store"})

async def promo_redeem_api(request):
    """POST /api/promo/redeem — активация промокода из приложения.

    Тело: {"device": "<токен устройства>", "code": "<код>"}.
    Продлевает доступ того устройства, которое активирует код.
    """
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"ok": False, "error": "bad json"}, status=400)
    token = str(body.get("device", "")).strip()
    code = str(body.get("code", "")).strip()
    if not token or not code:
        return web.json_response({"ok": False, "error": "device and code required"}, status=400)
    uid = uid_by_device(token)
    if uid is None:
        return web.json_response({"ok": False, "error": "unknown device"}, status=404)
    with db() as c:
        ok, msg, hours, label = promo_codes.redeem(c, code, uid)
        if not ok:
            return web.json_response({"ok": False, "error": msg}, status=400)
        # Продлеваем доступ: к текущему сроку или, если его нет, от текущего момента.
        u = get_user(uid)
        now = int(time.time())
        base = max(u.get("sub_until", 0), now)
        until = base + hours * 3600
        set_user(uid, sub_until=until)
        try:
            await provision(uid)
        except Exception as e:
            log.warning("promo provision failed uid=%s: %s", uid, e)
    days = (until - now) // 86400
    return web.json_response({"ok": True, "message": msg, "until": until, "days": days,
                              "plan": label},
                             headers={"Cache-Control": "no-store"})


async def promo_gen_api(request):
    """POST /api/promo/gen — генерация промокодов (только админ).

    Тело: {"type": "d7", "count": 10, "ttl": 0, "total": 1, "prefix": "ZD", "note": ""}.
    type — ключ из promo_codes.PROMO_TYPES. total — сколько раз можно применить код
    (0 = без ограничения). ttl — срок жизни кода в часах (0 = бессрочный).

    Нужен для раздачи кодов знакомым и для призов розыгрыша: коды выдаются
    списком, применяются в приложении через /api/promo/redeem.
    """
    if not admin_ok(request):
        return web.json_response({"error": "forbidden"}, status=403)
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"ok": False, "error": "bad json"}, status=400)
    ptype = str(body.get("type", "d7")).strip()
    if ptype not in promo_codes.PROMO_TYPES:
        return web.json_response({"ok": False, "error": "unknown type",
                                  "types": list(promo_codes.PROMO_TYPES.keys())}, status=400)
    try:
        count = max(1, min(int(body.get("count", 1)), 200))
        total = int(body.get("total", promo_codes.PROMO_TYPES[ptype][1]))
        ttl = max(0, int(body.get("ttl", 0)))
    except Exception:
        return web.json_response({"ok": False, "error": "bad numbers"}, status=400)
    prefix = str(body.get("prefix", "ZD")).strip().upper()[:8] or "ZD"
    note = str(body.get("note", ""))[:200]
    hours, default_total, label = promo_codes.PROMO_TYPES[ptype]
    if total is None:
        total = default_total
    made = []
    with db() as c:
        for _ in range(count):
            code, _id = promo_codes.make_promo(c, ptype=ptype, total=total,
                                               expires_in=ttl, note=note)
            made.append(code)
    return web.json_response({"ok": True, "codes": made, "type": ptype, "label": label,
                              "hours": hours, "total": total, "ttl_hours": ttl},
                             headers={"Cache-Control": "no-store"})


async def client_config_api(request):
    """GET /api/client-config?device=<token>[&route=<имя маршрута>] — конфиг для клиента.

    Клиент перебирает маршруты: если текущий не даёт трафика, он просит
    следующий по имени. Так переживаем зарезанный у провайдера маршрут.
    """
    token = request.query.get("device", "").strip()
    route = request.query.get("route", "").strip()
    if not token:
        return web.json_response({"ok": False, "error": "no device token"}, status=400)
    uid = uid_by_device(token)
    if not uid:
        # Ключ устройства мог быть удалён очисткой или переустановкой приложения.
        # Вместо ошибки выдаём новый ключ и продлеваем сессию: клиент продолжит
        # работу без ручной переустановки и переподключения.
        if re.fullmatch(r"[a-f0-9]{32,64}", token):
            now2 = int(time.time())
            ip = request.headers.get("X-Forwarded-For", request.remote or "").split(",")[0].strip()
            refresh_key = ip + ":device:" + token[:16]
            hits = [t for t in BOOTSTRAP_WINDOW.get(refresh_key, []) if now2 - t < 3600]
            if len(hits) < 8:
                hits.append(now2); BOOTSTRAP_WINDOW[refresh_key] = hits
                uid = -(int(hashlib.sha256(("zd-bootstrap:" + token).encode()).hexdigest()[:14], 16) or 1)
                set_user(uid, trial_until=now2 + TRIAL_HOURS * 3600, trial_used=1)
                with db() as c:
                    c.execute("INSERT OR REPLACE INTO devices(token, uid, created) VALUES(?,?,?)",
                              (token, uid, int(time.time())))
                log.info("device token reissued uid=%s", uid)
        else:
            return web.json_response({"ok": False, "error": "unknown device"}, status=404)
    u = get_user(uid)
    st, until = state_of(u)
    if st == "none":
        # Первичный доступ (bootstrap) продлеваем: это тот же клиент, что в приложении.
        if uid < 0:
            now2 = int(time.time())
            ip = request.headers.get("X-Forwarded-For", request.remote or "").split(",")[0].strip()
            refresh_key = ip + ":device:" + token[:16]
            hits = [t for t in BOOTSTRAP_WINDOW.get(refresh_key, []) if now2 - t < 3600]
            if len(hits) < 8:
                hits.append(now2); BOOTSTRAP_WINDOW[refresh_key] = hits
                set_user(uid, trial_until=now2 + 7200, trial_used=1)
                u = get_user(uid)
                st, until = state_of(u)
    if st == "none":
        return web.json_response({"ok": False, "error": "no subscription"}, status=403)
    try:
        if not await provision(uid):
            return web.json_response({"ok": False, "error": "route provisioning failed"}, status=503)
    except Exception as e:
        log.error("client-config provision failed uid=%s: %s", uid, e)
        return web.json_response({"ok": False, "error": "route provisioning failed"}, status=503)
    cfg, server, routes = build_xray_config(uid, u["uuid"], route=route)
    if not cfg:
        return web.json_response({"ok": False, "error": "no route"}, status=503)
    return web.json_response({"ok": True, "config": cfg, "server": server, "routes": routes,
                              "routes_info": routes_info(),
                              "ads": ads_for(u, st), "state": st,
                              "ad_free_days": AD_FREE_DAYS,
                              "until": until, "uid": uid,
                              "days": max(0, (until - int(time.time())) // 86400),
                              "plan": plan_of(uid),
                              "ping": route_ping(server),
                              "device": token,
                              "uuid": u["uuid"]})

async def payments_history_api(request):
    """GET /api/payments/history?device=<token> — история платежей пользователя."""
    token = request.query.get("device", "").strip()
    uid = uid_by_device(token)
    if not uid:
        return web.json_response({"ok": False, "error": "unknown device"}, status=404)
    with db() as c:
        rows = c.execute("SELECT plan, stars, ts, status FROM payments WHERE uid=? ORDER BY id DESC LIMIT 50", (uid,)).fetchall()
    out = [{"plan": r["plan"], "stars": r["stars"], "ts": r["ts"], "status": r["status"]} for r in rows]
    return web.json_response({"ok": True, "payments": out})

async def member_check_api(request):
    """Проверка подписки пользователя на каналы сервиса (для бонуса в ПОДТЕКСТ).

    GET /api/member/check?uid=<telegram_id> — подписан ли пользователь хотя бы на один канал.
    """
    if not admin_ok(request):
        return web.json_response({"error": "forbidden"}, status=403)
    try:
        uid = int(request.query.get("uid", "0"))
    except ValueError:
        return web.json_response({"error": "bad uid"}, status=400)
    if uid <= 0:
        return web.json_response({"error": "bad uid"}, status=400)
    global bot
    if bot is None and BOT_TOKEN:
        bot = Bot(token=BOT_TOKEN)
    result = {"ok": True, "uid": uid, "subscribed": False, "channels": {}}
    for cid in CHANNEL_IDS:
        try:
            m = await bot.get_chat_member(int(cid), uid)
            status = getattr(m, "status", "")
            member = status in ("member", "administrator", "creator", "restricted")
        except Exception as e:
            status = "error"; member = False
            log.info("member check %s uid=%s: %s", cid, uid, e)
        result["channels"][cid] = {"status": status, "member": member}
        if member:
            result["subscribed"] = True
    return web.json_response(result)


async def nodediag_api(request):
    """Диагностика нод: где рабочий конфиг Xray и есть ли там клиент (ops)."""
    if not admin_ok(request):
        return web.json_response({"error": "forbidden"}, status=403)
    try:
        return web.json_response({"ok": True, "diag": await xray_admin.node_diag()})
    except Exception as e:
        return web.json_response({"ok": False, "error": str(e)[:300]}, status=500)


APK_PROXY_PATH = "/api/apk"
NEXT_APK_PROXY_PATH = "/api/apk-next"

# Старое приложение «Next» (com.zdostup.app.next) — другой пакет, но тот же ключ
# подписи, поэтому обновляется поверх себя своим же APK.
NEXT_APK_VERSION = "1.0.25"
NEXT_APK_VERSION_CODE = 25
NEXT_APK_URL = ("https://github.com/eva0505svk2309-prog/zdostup-app-next/releases/download/"
                f"v{NEXT_APK_VERSION}/zashishchenny-dostup-{NEXT_APK_VERSION}.apk")

# Кэш раздаваемых APK на диске: файл 150 МБ, качать его с GitHub на каждый запрос
# дорого. Кэшируем по имени, отдаём с диска.
APK_CACHE_DIR = os.getenv("APK_CACHE_DIR", "/tmp/apk-cache")


async def _serve_apk(request, url, filename):
    """Отдаём APK с диск-кэша, при промахе — тянем с GitHub и кладём в кэш.

    Поддерживаем Range: телефон рвёт соединение на середине файла
    («Software caused connection abort»), и клиент продолжает загрузку
    с последнего полученного байта, а не начинает заново.
    """
    os.makedirs(APK_CACHE_DIR, exist_ok=True)
    cache_path = os.path.join(APK_CACHE_DIR, filename)
    if not (os.path.exists(cache_path) and os.path.getsize(cache_path) > 1024 * 1024):
        logging.info("APK: скачиваем %s в кэш", url)
        tmp = cache_path + ".part"
        try:
            async with aiohttp_session.ClientSession() as sess:
                async with sess.get(url, allow_redirects=True,
                                   timeout=aiohttp_session.ClientTimeout(total=600)) as r:
                    if r.status != 200:
                        logging.warning("APK: источник %s ответил %s", url, r.status)
                        return web.Response(status=502, text="upstream error")
                    with open(tmp, "wb") as f:
                        async for chunk in r.content.iter_chunked(262144):
                            if chunk:
                                f.write(chunk)
            os.replace(tmp, cache_path)
        except Exception as e:
            logging.warning("APK: не удалось получить %s: %s", url, e)
            return web.Response(status=502, text="upstream error")
    size = os.path.getsize(cache_path)
    start = 0
    rng = request.headers.get("Range") or ""
    m = re.match(r"bytes=(\d*)-(\d*)", rng.strip()) if rng else None
    if m:
        s = m.group(1)
        e_ = m.group(2)
        if s:
            start = int(s)
        elif e_:
            start = max(0, size - int(e_))
        if start >= size:
            start = 0
    end_limit = size - 1
    if m and m.group(1) and m.group(2):
        e_ = int(m.group(2))
        if e_ < size:
            end_limit = e_
    length = end_limit - start + 1
    headers = {
        "Content-Type": "application/vnd.android.package-archive",
        "Content-Disposition": 'attachment; filename="%s"' % filename,
        "Accept-Ranges": "bytes",
        "Cache-Control": "no-store",
        "Content-Length": str(length),
    }
    if m:
        headers["Content-Range"] = "bytes %d-%d/%d" % (start, end_limit, size)
    # Любой Range-запрос (даже bytes=0-) должен давать 206 + Content-Range,
    # иначе клиент не может продолжить докачку с места обрыва.
    resp = web.StreamResponse(status=206 if m else 200, headers=headers)
    await resp.prepare(request)
    try:
        with open(cache_path, "rb") as f:
            if start:
                f.seek(start)
            sent = 0
            while sent < length:
                chunk = f.read(min(262144, length - sent))
                if not chunk:
                    break
                await resp.write(chunk)
                sent += len(chunk)
        logging.info("APK: отдаём %s (с %s, %s байт) из кэша", filename, start, sent)
    except Exception as e:
        logging.warning("APK proxy err: %s", e)
        try:
            await resp.write_eof()
        except Exception:
            pass
        return resp
    await resp.write_eof()
    return resp


async def apk_proxy(request):
    """Раздача APK основного приложения через наш сервер.

    Клиент раньше качал файл напрямую с GitHub. Если включён VPN этого же проекта,
    соединение с github.com уходило в сам VPN и загрузка падала с «не удалось скачать».
    Теперь файл тянет сервер (он ходит в GitHub без клиентского туннеля), а клиент
    забирает APK с нашего домена — конфликта с VPN больше нет.
    """
    return await _serve_apk(request, APK_URL, "zashishchenny-dostup-%s.apk" % APK_VERSION)


async def apk_proxy_next(request):
    """Раздача APK старого приложения «Next» (com.zdostup.app.next).

    Тот же ключ подписи, поэтому Next обновляется поверх себя: кнопка «Обновить»
    в Next работает как обычная.
    """
    return await _serve_apk(request, NEXT_APK_URL, "zashishchenny-dostup-next-%s.apk" % NEXT_APK_VERSION)


def app_version_api(request):
    """Текущая версия Android-клиента: клиент спрашивает обновление по этому адресу.

    Старое приложение «Next» (com.zdostup.app.next) — другой пакет и другая подпись:
    поверх него наш APK не встаёт, а ставится рядом. Чтобы не было вечного круга
    «скачал — не обновилось», Next получает свою же версию (обновления нет).
    """
    pkg = request.query.get("pkg", "")
    if pkg.endswith(".next"):
        proto_n = request.headers.get("X-Forwarded-Proto", "https")
        host_n = request.headers.get("X-Forwarded-Host") or request.host or SUB_HOST
        return web.json_response({"ok": True, "version_code": NEXT_APK_VERSION_CODE,
                                  "version_name": NEXT_APK_VERSION,
                                  "url": "%s://%s%s" % (proto_n, host_n, NEXT_APK_PROXY_PATH),
                                  "notes": "Обновление Next 1.0.25: загрузка APK продолжается с места обрыва (докачка по Range), есть запасные адреса.",
                                  "mandatory": False})
    proto = request.headers.get("X-Forwarded-Proto", "https")
    host = request.headers.get("X-Forwarded-Host") or request.host or SUB_HOST
    return web.json_response({
        "ok": True,
        "version_code": APK_VERSION_CODE,
        "version_name": APK_VERSION,
        "url": "%s://%s%s" % (proto, host, APK_PROXY_PATH),
        "notes": APK_NOTES,
        "mandatory": False,
    })


def build_app():
    app = web.Application(middlewares=[error_mw])
    app.router.add_get("/sub/{uuid}", sub_handler)
    app.router.add_get("/health", health)
    app.router.add_get("/status", status_page)
    app.router.add_get("/widget", widget_page)
    app.router.add_get("/", landing)
    app.router.add_get("/open-client", open_client)
    app.router.add_get("/api/speed", speed_api)
    app.router.add_get("/api/nodes", nodes_api)
    app.router.add_get("/api/nodediag", nodediag_api)
    app.router.add_get("/api/app-version", app_version_api)
    app.router.add_get(APK_PROXY_PATH, apk_proxy)
    app.router.add_get(NEXT_APK_PROXY_PATH, apk_proxy_next)
    app.router.add_get("/open-app", open_app_page)
    app.router.add_get("/download", download_apk)
    app.router.add_get("/terms", terms_page)
    app.router.add_get("/pay", pay_page)
    app.router.add_get("/pay/done", pay_done_page)
    app.router.add_post("/api/pay/create", pay_create_api)
    app.router.add_get("/api/pay/status", pay_status_api)
    app.router.add_post("/api/pay/webhook", pay_webhook_api)
    app.router.add_get("/privacy", doc_privacy)
    app.router.add_get("/aup", doc_aup)
    app.router.add_get("/refund", doc_refund)
    app.router.add_get("/support", doc_support)
    app.router.add_get("/reqs", doc_reqs)
    app.router.add_get("/app", mini_app_page)
    app.router.add_get("/app/", mini_app_page)
    app.router.add_get("/offer", terms_page)
    app.router.add_get("/api/provision", provision_api)
    app.router.add_get("/api/clients", clients_api)
    app.router.add_get("/api/diag", diag_api)
    app.router.add_get("/api/cleanup", cleanup_api)
    app.router.add_get("/api/restore", restore_api)
    app.router.add_get("/api/db", db_api)
    app.router.add_get("/api/payments", payments_api)
    app.router.add_get("/api/analytics", analytics_api)
    app.router.add_get("/api/links/check", links_check_api)
    app.router.add_post("/api/nodes/override", nodes_override_api)
    app.router.add_get("/api/grant", grant_api)
    app.router.add_get("/api/member/check", member_check_api)
    app.router.add_get("/api/client-bootstrap", client_bootstrap_api)
    app.router.add_post("/api/promo/redeem", promo_redeem_api)
    app.router.add_post("/api/promo/gen", promo_gen_api)
    app.router.add_get("/api/client-config", client_config_api)
    app.router.add_get("/api/payments/history", payments_history_api)
    app.router.add_get("/api/purge", purge_api)
    app.router.add_get("/api/payments/mark_refunded", mark_refunded_api)
    app.router.add_get("/api/refund", refund_api)
    return app

CLEANUP_STATE = {"last_run": 0, "last_error": "", "runs": 0, "removed": 0, "checked": 0}


async def cleanup_once():
    """Один проход: убрать с нод клиентов, у которых истёк доступ."""
    now = int(time.time())
    with db() as c:
        # клиент сносим только когда истёк И триал, И подписка.
        # Условие OR сносило бы клиента у оплативших, у которых истёк триал.
        rows = c.execute(
            "SELECT uid, uuid FROM users WHERE uuid!='' AND provisioned=1 "
            "AND (sub_until<=0 OR sub_until<?) AND (trial_until<=0 OR trial_until<?)",
            (now, now)).fetchall()
    CLEANUP_STATE["checked"] = len(rows)
    # сироты: клиенты на нодах, которых больше нет в БД (тесты, ручные удаления)
    try:
        with db() as c:
            live = {r["uuid"] for r in c.execute("SELECT uuid FROM users WHERE uuid!='' AND (sub_until>? OR trial_until>?)", (now, now)).fetchall()}
        for uuid_ in list(xray_admin._load_map().keys()):
            if uuid_ not in live:
                if await xray_admin.del_client(uuid_):
                    CLEANUP_STATE["removed"] += 1
                    log.info("orphan client removed uuid=%s", uuid_)
    except Exception as e:
        log.warning("orphan sweep failed: %s", e)
    # Мягкий режим: истёк триал, подписки нет — доступ не рвём, а продлеваем
    # в grace-период, где в приложении показывается реклама.
    if ADS_ENABLED and GRACE_DAYS > 0:
        with db() as c:
            cand = c.execute(
                "SELECT uid, uuid, trial_until FROM users WHERE uuid!='' AND provisioned=1 "
                "AND (sub_until<=0 OR sub_until<?) AND trial_until<=? AND grace_until<=? "
                "AND trial_until > ?",
                (now, now, now, now - GRACE_DAYS * 86400)).fetchall()
        for r in cand:
            until = now + GRACE_DAYS * 86400
            set_user(r["uid"], grace_until=until)
            log.info("grace granted uid=%s until=%s", r["uid"], until)
        if cand:
            with db() as c:
                rows = c.execute(
                    "SELECT uid, uuid FROM users WHERE uuid!='' AND provisioned=1 "
                    "AND (sub_until<=0 OR sub_until<?) AND (trial_until<=0 OR trial_until<?) "
                    "AND grace_until<=?",
                    (now, now, now)).fetchall()

    for r in rows:
        ok = await xray_admin.del_client(r["uuid"])
        if ok:
            set_user(r["uid"], provisioned=0)
            CLEANUP_STATE["removed"] += 1
            log.info("cleanup uid=%s uuid=%s", r["uid"], r["uuid"])
    # Тестовые записи (uid <= 0) — от них шли уведомления с "chat not found".
    #
    # ВАЖНО: раньше здесь стояло безусловное "DELETE FROM users WHERE uid <= 0".
    # Так удалялись ВСЕ временные сессии, созданные через /api/client-bootstrap
    # (у них отрицательный uid): клиент терял свой device-токен, сервер на
    # следующий запрос отвечал "unknown device", и доступ пропадал. Именно
    # поэтому доступ слетал примерно раз в час и приходилось переподключаться
    # вручную. Теперь удаляются только тестовые записи, у которых истёк и
    # триал, и подписка; живые сессии остаются.
    try:
        with db() as c:
            n = c.execute(
                "DELETE FROM users WHERE uid <= 0 AND provisioned=0 "
                "AND (sub_until<=0 OR sub_until<?) AND (trial_until<=0 OR trial_until<?)",
                (now, now)).rowcount
            if n:
                log.info("test users purged: %s", n)
            # Устройства, чей uid уже не существует, тоже чистим.
            c.execute("DELETE FROM devices WHERE uid NOT IN (SELECT uid FROM users)")
    except Exception as e:
        log.warning("test user purge failed: %s", e)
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
        await asyncio.sleep(900)


# ---------------- Живой failover маршрутов ----------------
async def refresh_route_health():
    nodes=list(_load_nodes())
    vals=await asyncio.gather(*[probe_node(n.get("host"), int(n.get("port",443)), timeout=3.0, rounds=2) for n in nodes])
    rows={}
    for n,ms in zip(nodes,vals):
        rows[n.get("name") or n.get("host")]={"ok": ms is not None, "ms": round(ms) if ms is not None else None,
            "host": n.get("host"), "port": n.get("port",443), "type": n.get("type","reality")}
    ROUTE_HEALTH.update({"updated":int(time.time()),"rows":rows,"checks":ROUTE_HEALTH.get("checks",0)+1})
    return rows

async def route_health_loop():
    while True:
        try: await refresh_route_health()
        except Exception as e: log.warning("route health: %s",e)
        await asyncio.sleep(ROUTE_PROBE_INTERVAL)

# ---------------- Виджет статуса ----------------
WIDGET_HTML = """<!doctype html><html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Статус сервиса</title>
<style>body{margin:0;font:14px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;
background:transparent;color:#111}
.card{padding:14px 16px;border:1px solid #e3e6ea;border-radius:12px;background:#fff}
h3{margin:0 0 8px;font-size:14px;font-weight:600}
.ok{color:#137333;font-weight:600}.bad{color:#b3261e;font-weight:600}
ul{margin:8px 0 0;padding-left:18px}li{margin:2px 0}
.small{color:#5f6368;font-size:12px;margin-top:8px}
a{color:#1a73e8}</style></head><body>
<div class="card" id="c">Загрузка…</div>
<script>
fetch("__API__/api/nodes").then(r=>r.json()).then(d=>{
  var t=d.transports_live||{},live=d.routes_live,total=d.routes_total;
  var s='<h3>Статус сервиса</h3>';
  s+='<div class="'+(live>0?'ok':'bad')+'">Маршрутов в работе: '+live+' из '+total+'</div>';
  s+='<ul>';
  for(var k in t){s+='<li>'+k.toUpperCase()+' — '+t[k]+'</li>';}
  s+='</ul><div class="small">Обновлено автоматически</div>';
  document.getElementById('c').innerHTML=s;
}).catch(function(){document.getElementById('c').innerHTML='<div class="bad">Статус временно недоступен</div>';});
</script></body></html>"""


async def widget_page(request):
    """Виджет статуса для встраивания на сторонние сайты (естественные бэк-линки)."""
    api = str(request.url.with_query(None)).rsplit("/", 1)[0]
    html = WIDGET_HTML.replace("__API__", api)
    return web.Response(text=html, content_type="text/html")


async def status_page(request):
    """Статус маршрутов.

    Раньше считались только узлы, попавшие в ROUTE_HEALTH, из-за чего /status
    и виджет могли показывать разные числа с /api/nodes. Теперь источник один:
    все маршруты из конфигурации, живость — из свежей проверки.
    """
    if not ROUTE_HEALTH.get("rows"):
        await refresh_route_health()
    health = ROUTE_HEALTH.get("rows") or {}
    cfg = _load_nodes()
    live = 0
    by_type = {}
    for n in cfg:
        row = health.get(n.get("name") or n.get("host")) or {}
        ok = bool(row.get("ok"))
        t = n.get("type", "reality")
        by_type[t] = by_type.get(t, 0) + (1 if ok else 0)
        live += 1 if ok else 0
    return web.json_response({"ok": live > 0, "routes_live": live, "routes_total": len(cfg),
        "transports_live": by_type, "updated": ROUTE_HEALTH.get("updated"),
        "checks": ROUTE_HEALTH.get("checks")})

# ---------------- Мониторинг ----------------
WATCH_HOST = os.getenv("WATCH_HOST", "")     # опциональный внешний host; основная проверка всегда локальная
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
    # Внутренний watchdog проверяет сам процесс через localhost. Проверка публичного
    # домена при рестарте Railway давала ложный 502 и могла тревожить администратора.
    url = f"http://127.0.0.1:{os.getenv('PORT', '8080')}/health"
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
GUIDE_VERSION = "1.0.12"
GUIDE_HTML = ("<b>🛡 Защищённый доступ — подключение</b>\n\n"
"<b>Android</b>\n"
f"1️⃣ Скачайте наш клиент: https://{SUB_HOST}/download\n"
"2️⃣ В боте откройте /device и нажмите «Открыть и привязать».\n"
"3️⃣ В приложении нажмите большую кнопку подключения и разрешите Android создать VPN.\n\n"
"Клиент получает список маршрутов (Reality и XHTTP) и сам переключается на тот, который отвечает: "
"если выбранный маршрут не даёт трафик, приложение автоматически берёт следующий. "
"Переключать сервер вручную обычно не требуется.\n\n"
"Сервис даёт защищённый канал до наших серверов. Он не усиливает радиосигнал и не работает, "
"если мобильная сеть сама недоступна.\n\n"
"<b>iPhone и другие устройства</b>\n"
f"Откройте страницу https://{SUB_HOST}/open-client и выберите совместимое приложение.\n\n"
"Если уже включён Proton VPN или другой VPN, Android попросит отключить его: одновременно работает только один VPN.\n\n"
"Оплата — Telegram Stars. Состояние серверов: /status")

async def publish_guide_once(bot: Bot):
    """Публикует инструкцию подключения в канал один раз (отметка в БД)."""
    if os.getenv("GUIDE_AUTO", "1") != "1":
        log.info("guide auto-publish disabled")
        return
    try:
        with db() as c:
            c.execute("CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT)")
            pending = []
            for channel_id in dict.fromkeys(CHANNEL_IDS):
                key = "guide_published:" + str(channel_id)
                row = c.execute("SELECT v FROM meta WHERE k=?", (key,)).fetchone()
                if not row or row["v"] != GUIDE_VERSION:
                    pending.append(channel_id)
            if not pending:
                log.info("guide version %s already published to all channels", GUIDE_VERSION)
                return
    except Exception as e:
        log.warning("guide meta check failed: %s", e)
        return
    try:
        sent = 0
        for channel_id in pending:
            try:
                await bot.send_message(int(channel_id), GUIDE_HTML, parse_mode=ParseMode.HTML,
                                       disable_web_page_preview=True)
                with db() as c:
                    c.execute("INSERT OR REPLACE INTO meta (k, v) VALUES (?, ?)",
                              ("guide_published:" + str(channel_id), GUIDE_VERSION))
                sent += 1
            except Exception as e:
                log.warning("guide publish failed channel=%s: %s", channel_id, e)
        log.info("guide version %s published to %s/%s pending channel(s)", GUIDE_VERSION, sent, len(pending))
    except Exception as e:
        log.warning("guide publish failed: %s", e)

# ---------------- Контент-машина ----------------
PROMO_TICK = int(os.getenv("PROMO_TICK", "300"))          # как часто проверять очередь, сек
STATUS_TICK = int(os.getenv("STATUS_TICK", "86400"))       # интервал статус-поста, сек
# Свои каналы пока без подписчиков: автопостинг в них по умолчанию выключен.
# Основной канал привлечения — внешние площадки (см. external.py).
OWN_CHANNEL_POSTS = os.getenv("OWN_CHANNEL_POSTS", "0") == "1"
CONTENT_SEED = os.getenv("CONTENT_SEED", "0") == "1"
STATUS_LAST = {"ts": 0}


def status_post_text():
    """Собирает статус-пост из живых данных маршрутов."""
    rows = list((ROUTE_HEALTH.get("rows") or {}).values())
    if not rows:
        return ""
    live = sum(1 for x in rows if x.get("ok"))
    by_type = {}
    for x in rows:
        t = x.get("type") or "other"
        by_type[t] = by_type.get(t, 0) + (1 if x.get("ok") else 0)
    parts = []
    for t in ("reality", "xhttp", "mtproto"):
        if by_type.get(t):
            parts.append("%s — %d" % (t.upper() if t != "mtproto" else "MTProto", by_type[t]))
    lat = []
    for x in rows:
        ms = x.get("ms") or x.get("latency")
        if x.get("ok") and isinstance(ms, (int, float)):
            lat.append(ms)
    lat_line = ""
    if lat:
        lat_line = "\nЗадержка до ближайшей ноды: %d мс" % min(lat)
    stamp = time.strftime("%d.%m, %H:%M", time.localtime())
    return ("<b>🛡 Статус на %s МСК</b>\n"
            "Маршрутов в работе: %d из %d\n"
            "%s%s\n"
            "Клиент v%s · подписка обновляется автоматически\n\n"
            "Канал: @zashishchenny_dostup_official") % (
                stamp, live, len(rows), ", ".join(parts), lat_line, APK_VERSION)


async def publish_queued_posts(bot: Bot):
    """Публикует посты, у которых наступило время. Проверка стоп-листа обязательна."""
    now = int(time.time())
    with db() as c:
        rows = c.execute("SELECT id, channel, text FROM posts WHERE status='queued' AND publish_at<=? "
                         "ORDER BY publish_at LIMIT 10", (now,)).fetchall()
        rows = [dict(r) for r in rows]
    for r in rows:
        ok, reason = safe_text(r["text"])
        if not ok:
            with db() as c:
                c.execute("UPDATE posts SET status='blocked' WHERE id=?", (r["id"],))
            log.warning("post %s blocked by stop-list: %s", r["id"], reason)
            continue
        try:
            await bot.send_message(int(r["channel"]), r["text"], parse_mode=ParseMode.HTML,
                                   disable_web_page_preview=True)
            with db() as c:
                c.execute("UPDATE posts SET status='published', published_at=? WHERE id=?",
                          (int(time.time()), r["id"]))
            log.info("post %s published to %s", r["id"], r["channel"])
        except Exception as e:
            log.warning("post %s publish failed: %s", r["id"], e)


async def publish_status_post(bot: Bot):
    """Ежедневный статус-пост в инженерный канал."""
    if os.getenv("STATUS_POST", "0") != "1" or not OWN_CHANNEL_POSTS:
        return
    now = int(time.time())
    if now - STATUS_LAST["ts"] < STATUS_TICK:
        return
    if not ROUTE_HEALTH.get("rows"):
        await refresh_route_health()
    text = status_post_text()
    if not text:
        return
    ok, reason = safe_text(text)
    if not ok:
        log.warning("status post blocked: %s", reason)
        return
    try:
        await bot.send_message(int(CHANNEL_MAP["eng"]), text, parse_mode=ParseMode.HTML,
                               disable_web_page_preview=True)
        STATUS_LAST["ts"] = now
        log.info("status post published")
    except Exception as e:
        log.warning("status post failed: %s", e)


async def promo_loop(bot: Bot):
    """Единый цикл контент-машины: очередь постов + ежедневный статус."""
    if CONTENT_SEED:
        try:
            with db() as c:
                added = seed_posts(c, CHANNEL_MAP)
            if added:
                log.info("content plan seeded: %d posts", added)
        except Exception as e:
            log.warning("content plan seed failed: %s", e)
    while True:
        try:
            await publish_queued_posts(bot)
            await publish_status_post(bot)
        except Exception as e:
            log.warning("promo loop error: %s", e)
        await asyncio.sleep(PROMO_TICK)


async def setup_webapp(bot: Bot):
    """Регистрируем Mini App: кнопка меню и команда /app открывают тарифы."""
    url = f"https://{SUB_HOST}/app"
    try:
        await bot.set_chat_menu_button(menu_button=MenuButtonWebApp(text="Тарифы", web_app=WebAppInfo(url=url)))
        log.info("menu button set: %s", url)
    except Exception as e:
        log.warning("menu button failed: %s", e)
    cmds = [
        BotCommand(command="start", description="Попробовать"),
        BotCommand(command="app", description="Тарифы и оплата"),
        BotCommand(command="my", description="Моя подписка"),
        BotCommand(command="device", description="Скачать и привязать Android-клиент"),
        BotCommand(command="speed", description="Замерить скорость"),
        BotCommand(command="node", description="Выбрать сервер"),
        BotCommand(command="status", description="Статус серверов"),
        BotCommand(command="post", description="Опубликовать в канал"),
        BotCommand(command="ref", description="Пригласить друга"),
        BotCommand(command="mira", description="Бонус через Mira"),
        BotCommand(command="faq", description="Вопросы"),
        BotCommand(command="support", description="Поддержка"),
    ]
    try:
        await bot.set_my_commands(cmds)
        log.info("bot commands registered: %s", [c.command for c in cmds])
    except Exception as e:
        log.warning("set commands failed: %s", e)


NOTIFIED = set()  # uid -> отметка о последней отправке напоминания

async def notify_expiring(bot: Bot):
    """Напоминание об окончании оплаченного доступа + предложение продлить."""
    now = int(time.time())
    horizon = now + 3 * 86400
    rows = db().execute(
        "SELECT uid, uuid, sub_until FROM users WHERE sub_until > 0 AND sub_until <= ?",
        (horizon,)).fetchall()
    sent = 0
    for r in rows:
        uid = r["uid"]
        left = max(0, (r["sub_until"] - now) // 86400)
        key = (uid, r["sub_until"])
        if key in NOTIFIED:
            continue
        NOTIFIED.add(key)
        try:
            u = get_user(uid)
            st, until = state_of(u)
            if st != "active":
                continue
            rows_kb = []
            for k, (stars, days, name) in PLANS.items():
                rows_kb.append([InlineKeyboardButton(text=f"{name} — {stars} ⭐",
                                                     callback_data=f"pay:{k}")])
            rows_kb.append([InlineKeyboardButton(text="📢 Канал", url=CHANNEL_URL)])
            await bot.send_message(uid, (
                "<b>Доступ заканчивается</b>\n"
                f"Осталось {left} дн. (до {time.strftime('%d.%m.%Y', time.localtime(r['sub_until']))}).\n\n"
                "Продлите подписку — доступ и все маршруты останутся в силе, "
                "новый период начнётся сразу после оплаты."),
                parse_mode=ParseMode.HTML,
                reply_markup=InlineKeyboardMarkup(inline_keyboard=rows_kb))
            sent += 1
        except Exception as e:
            log.warning("expiry notify failed uid=%s: %s", uid, e)
    if sent:
        log.info("expiry notifications sent: %s", sent)


TRIAL_NOTIFIED = set()


async def notify_trial_expiring(bot: Bot):
    """Напоминание за 2 часа до конца пробного периода + предложение продлить.
    Раньше напоминание было только для оплаченных подписок, поэтому триал
    тихо истекал и пользователь уходил без оплаты."""
    now = int(time.time())
    horizon = now + 2 * 3600
    rows = db().execute(
        "SELECT uid, uuid, trial_until FROM users WHERE uid > 0 AND trial_until > 0 AND trial_until <= ? "
        "AND (sub_until IS NULL OR sub_until <= ?)", (horizon, now)).fetchall()
    sent = 0
    for r in rows:
        uid = r["uid"]
        key = (uid, r["trial_until"])
        if key in TRIAL_NOTIFIED:
            continue
        TRIAL_NOTIFIED.add(key)
        try:
            u = get_user(uid)
            if state_of(u)[0] != "trial":
                continue
            left = max(1, (r["trial_until"] - now) // 60)
            rows_kb = []
            for k, (stars, days, name) in PLANS.items():
                rows_kb.append([InlineKeyboardButton(text=f"{name} — {stars} ⭐",
                                                     callback_data=f"pay:{k}")])
            rows_kb.append([InlineKeyboardButton(text="🎁 Ещё +1 день по ссылке другу",
                                                 url=f"https://t.me/{os.getenv('BOT_USERNAME','vpn_bot')}?start=ref_{uid}")])
            await bot.send_message(uid, (
                "<b>Пробный период заканчивается</b>\n"
                f"Осталось {left} мин. После этого подключение перестанет работать.\n\n"
                "Продлите доступ — все маршруты и подписка останутся в силе."),
                parse_mode=ParseMode.HTML,
                reply_markup=InlineKeyboardMarkup(inline_keyboard=rows_kb))
            sent += 1
        except Exception as e:
            log.warning("trial notify failed uid=%s: %s", uid, e)
    if sent:
        log.info("trial expiry notifications sent: %s", sent)


async def notify_trial_expired(bot: Bot):
    """Сообщение после окончания триала: что произошло и как вернуться."""
    now = int(time.time())
    rows = db().execute(
        "SELECT uid, uuid, trial_until FROM users WHERE uid > 0 AND trial_until > ? AND trial_until <= ? "
        "AND (sub_until IS NULL OR sub_until <= ?)", (now - 12 * 3600, now, now)).fetchall()
    for r in rows:
        key = (r["uid"], r["trial_until"], "expired")
        if key in TRIAL_NOTIFIED:
            continue
        TRIAL_NOTIFIED.add(key)
        try:
            u = get_user(r["uid"])
            if state_of(u)[0] != "none":
                continue
            rows_kb = [[InlineKeyboardButton(text=f"{name} — {stars} ⭐", callback_data=f"pay:{k}")]
                       for k, (stars, days, name) in PLANS.items()]
            rows_kb.append([InlineKeyboardButton(text="🛟 Поддержка", callback_data="support")])
            await bot.send_message(r["uid"], (
                "<b>Пробный период завершён</b>\n\n"
                "Подключение отключено — это не поломка. Продлите доступ, и всё "
                "заработает без переустановки: подписка и маршруты те же самые.\n\n"
                "Если что-то не сработает — напишите в поддержку, разберёмся."),
                parse_mode=ParseMode.HTML,
                reply_markup=InlineKeyboardMarkup(inline_keyboard=rows_kb))
        except Exception as e:
            log.warning("trial expired msg failed uid=%s: %s", r["uid"], e)


async def notify_loop(bot: Bot):
    """Раз в 6 часов проверяем окончание доступа."""
    while True:
        try:
            await notify_expiring(bot)
            await notify_trial_expiring(bot)
            await notify_trial_expired(bot)
        except Exception as e:
            log.warning("notify loop error: %s", e)
        await asyncio.sleep(1800)


async def daily_report(bot: Bot):
    """Ежедневный отчёт админу: аналитика сервиса."""
    while True:
        try:
            c = db()
            now = int(time.time())
            day = 86400
            paid = c.execute("SELECT COUNT(*) n, COALESCE(SUM(stars),0) s FROM payments "
                             "WHERE status='paid' AND ts>=?", (now - day,)).fetchone()
            ref = c.execute("SELECT COUNT(*) n, COALESCE(SUM(stars),0) s FROM payments "
                            "WHERE status='refunded' AND ts>=?", (now - day,)).fetchone()
            active = sum(1 for r in c.execute("SELECT sub_until FROM users WHERE sub_until > ?",
                                              (now,)).fetchall())
            trials = c.execute("SELECT COUNT(*) n FROM users WHERE trial_used=1").fetchone()["n"]
            total_u = c.execute("SELECT COUNT(*) n FROM users").fetchone()["n"]
            live = sum(1 for r in (ROUTE_HEALTH.get("rows") or {}).values() if r.get("ok"))
            await bot.send_message(ADMIN_ID, (
                "<b>Сводка за сутки</b>\n"
                f"Оплат: {paid['n']} на {paid['s']} ⭐\n"
                f"Возвратов: {ref['n']} на {ref['s']} ⭐\n"
                f"Активных подписок: {active}\n"
                f"Триалов выдано: {trials} (всего юзеров: {total_u})\n"
                f"Живых маршрутов: {live}/{len(_load_nodes())}\n"
                f"Аналитика: https://{SUB_HOST}/api/analytics"),
                parse_mode=ParseMode.HTML)
        except Exception as e:
            log.warning("daily report error: %s", e)
        await asyncio.sleep(24 * 3600)


async def main():
    init_db()
    app = build_app()
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", int(os.getenv("PORT", "8080")))
    await site.start()
    log.info("http started, nodes=%s", len(_load_nodes()))
    if not BOT_TOKEN:
        log.warning("BOT_TOKEN empty — http only")
        while True:
            await asyncio.sleep(3600)
    dp = Dispatcher()
    dp.include_router(router)
    asyncio.create_task(cleanup_loop())
    asyncio.create_task(watch_loop())
    asyncio.create_task(route_health_loop())
    asyncio.create_task(setup_webapp(bot))
    asyncio.create_task(publish_guide_once(bot))
    asyncio.create_task(promo_loop(bot))
    asyncio.create_task(notify_loop(bot))
    asyncio.create_task(daily_report(bot))
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
