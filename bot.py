import re, hashlib
"""VPN-Ð±Ð¾Ñ Â«ÐÐ°ÑÐ¸ÑÑÐ½Ð½ÑÐ¹ Ð´Ð¾ÑÑÑÐ¿Â» â aiogram 3.
ÐÐ¿Ð»Ð°ÑÐ°: Telegram Stars (XTR, provider_token Ð¿ÑÑÑÐ¾Ð¹ â Ð´Ð»Ñ ÑÐ¸ÑÑÐ¾Ð²ÑÑ ÑÑÐ»ÑÐ³).
ÐÑÐ´Ð°ÑÐ°: Ð¿ÐµÑÑÐ¾Ð½Ð°Ð»ÑÐ½Ð°Ñ base64-Ð¿Ð¾Ð´Ð¿Ð¸ÑÐºÐ° + Ð¾ÑÐ´ÐµÐ»ÑÐ½ÑÐµ vless://.
Ð®Ñ.: ÑÐµÐºÐ¸ ÐÐÐ Ð¿ÑÐ¾Ð±Ð¸Ð²Ð°ÑÑÑÑ Ð¼Ð¾Ð´ÑÐ»ÐµÐ¼ npd_check (Ð¾Ð¿ÑÐ¸Ð¾Ð½Ð°Ð»ÑÐ½Ð¾, ÑÐ¼. NPD_* Ð¿ÐµÑÐµÐ¼ÐµÐ½Ð½ÑÐµ).

ÐÐµÑÐµÐ¼ÐµÐ½Ð½ÑÐµ Ð¾ÐºÑÑÐ¶ÐµÐ½Ð¸Ñ:
  BOT_TOKEN, ADMIN_ID, SUPPORT_USER, SUB_HOST, DB_PATH,
  XRAY_NODES (JSON), TRIAL_HOURS=24, TRIAL_GB=2,
  STARS_7D=250, STARS_30D=900, STARS_90D=2400, STARS_365D=8000,
  NPD_INN, NPD_TOKEN, NPD_CERT_PATH, NPD_CERT_PASS (Ð´Ð»Ñ ÑÐµÐºÐ¾Ð² ÐÐÐ)
"""
import os, json, time, base64, uuid, sqlite3, logging, asyncio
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

# ÐÐ¾ÑÑÐ¾ÑÐ½Ð½Ð°Ñ ÑÑÑÐ»ÐºÐ° Ð½Ð° Ð½Ð°Ñ Android-ÐºÐ»Ð¸ÐµÐ½Ñ (Ð¿Ð¾ÑÐ»ÐµÐ´Ð½ÑÑ Ð¾Ð¿ÑÐ±Ð»Ð¸ÐºÐ¾Ð²Ð°Ð½Ð½Ð°Ñ Ð²ÐµÑÑÐ¸Ñ).
APK_VERSION = "1.0.16"
APK_VERSION_CODE = 16
# ÐÐ»Ð¸ÐµÐ½Ñ ÑÐµÐ¿ÐµÑÑ ÑÐ¾Ð±Ð¸ÑÐ°ÐµÑÑÑ Ð¸ Ð¿ÑÐ±Ð»Ð¸ÐºÑÐµÑÑÑ Ð² zdostup-app-next.
APK_URL = ("https://github.com/eva0505svk2309-prog/zdostup-app-next/releases/download/"
           f"v{APK_VERSION}/zashishchenny-dostup-{APK_VERSION}.apk")
APK_NOTES = ("Появился ручной выбор сервера: тап по карточке «Текущий маршрут» — список из 7 маршрутов с задержкой, переключение в один тап. Плюс автопереподключение на резервный сервер при обрыве связи.")


def app_link(device_tok: str = "") -> str:
    """Deep-link Ð½Ð° Ð½Ð°Ñ Android-ÐºÐ»Ð¸ÐµÐ½Ñ: Ð¾ÑÐºÑÑÐ²Ð°ÐµÑ Ð¿ÑÐ¸Ð»Ð¾Ð¶ÐµÐ½Ð¸Ðµ Ð¸ Ð¿ÑÐ¸Ð²ÑÐ·ÑÐ²Ð°ÐµÑ ÑÑÑÑÐ¾Ð¹ÑÑÐ²Ð¾."""
    if device_tok:
        return f"zdostup://connect?device={device_tok}"
    return "zdostup://connect"

# ID ÐºÐ°Ð½Ð°Ð»Ð° Ð´Ð»Ñ Ð¿ÑÐ±Ð»Ð¸ÐºÐ°ÑÐ¸Ð¸ Ð¸Ð½ÑÑÑÑÐºÑÐ¸Ð¹. ÐÐ½Ð°ÑÐµÐ½Ð¸Ðµ Ð¿Ð¾ ÑÐ¼Ð¾Ð»ÑÐ°Ð½Ð¸Ñ â Ð¾ÑÐ¸ÑÐ¸Ð°Ð»ÑÐ½ÑÐ¹ ÐºÐ°Ð½Ð°Ð».
CHANNEL_ID = os.getenv("CHANNEL_ID", "-1006013074776")
# ÐÐ°Ð½Ð°Ð»Ñ, Ð¿Ð¾Ð´Ð¿Ð¸ÑÐºÐ° Ð½Ð° ÐºÐ¾ÑÐ¾ÑÑÐµ ÑÑÐ¸ÑÐ°ÐµÑÑÑ Ð±Ð¾Ð½ÑÑÐ¾Ð¼ (Ð²ÑÐ¾ÑÐ¾Ð¹ â Ð»Ð¸ÑÐ½ÑÐ¹ ÐºÐ°Ð½Ð°Ð» ÑÐµÑÐ²Ð¸ÑÐ°).
CHANNEL_IDS = [c.strip() for c in os.getenv("CHANNEL_IDS", CHANNEL_ID + ",-1005971019585").split(",") if c.strip()]

# ÐÐ°ÑÑÐ° Â«ÑÐ¾Ð»Ñ ÐºÐ°Ð½Ð°Ð»Ð°Â» -> ID. eng â Ð¸Ð½Ð¶ÐµÐ½ÐµÑÐ½ÑÐ¹ ÐºÐ°Ð½Ð°Ð», svc â ÐºÐ°Ð½Ð°Ð» ÑÐµÑÐ²Ð¸ÑÐ°.
# ÐÑÐ±Ð»Ð¸ Ð¼ÐµÐ¶Ð´Ñ ÐºÐ°Ð½Ð°Ð»Ð°Ð¼Ð¸ Ð·Ð°Ð¿ÑÐµÑÐµÐ½Ñ: Ð¾Ð´Ð¸Ð½ Ð¿Ð¾ÑÑ Ð¿ÑÐ±Ð»Ð¸ÐºÑÐµÑÑÑ ÑÐ¾Ð²Ð½Ð¾ Ð² Ð¾Ð´Ð¸Ð½ ÐºÐ°Ð½Ð°Ð».
CHANNEL_MAP = {
    "eng": os.getenv("CHANNEL_ID_ENG", CHANNEL_ID),
    "svc": os.getenv("CHANNEL_ID_SVC", "-1005971019585"),
}

# ÐÐ»Ð¾Ð±Ð°Ð»ÑÐ½ÑÐ¹ ÑÐºÐ·ÐµÐ¼Ð¿Ð»ÑÑ Ð±Ð¾ÑÐ°: Ð¸ÑÐ¿Ð¾Ð»ÑÐ·ÑÐµÑÑÑ Ð¸ Ð² ÑÐµÐ½Ð´Ð»ÐµÑÐ°Ñ, Ð¸ Ð² Ð²ÐµÐ±-ÑÐ½Ð´Ð¿Ð¾Ð¸Ð½ÑÐ°Ñ.
bot = Bot(token=BOT_TOKEN) if BOT_TOKEN else None
WEB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web")
DB_PATH = os.getenv("DB_PATH", "vpn.sqlite3")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0") or 0)
SUPPORT_USER = os.getenv("SUPPORT_USER", "")
ADMIN_TOKEN = os.getenv("ADMIN_TOKEN", "")
MAP_PATH = os.getenv("XRAY_MAP_PATH", "xray_clients.json")
TRIAL_HOURS = int(os.getenv("TRIAL_HOURS", "24"))
TRIAL_GB = float(os.getenv("TRIAL_GB", "2"))
# ÐÑÐ°Ð¹Ñ Ð²ÑÑÐ¾Ð²Ð½ÐµÐ½ Ð¿Ð¾ ÑÑÐ½ÐºÑ Ð Ð¤ (Ð¼ÐµÐ´Ð¸Ð°Ð½Ð° 250-350 â½/Ð¼ÐµÑ, Ð½Ð¾ÑÐ±ÑÑ 2026).
# ÐÐ»Ð¸Ð½Ð½ÑÐµ ÑÑÐ¾ÐºÐ¸ Ð´ÐµÑÐµÐ²Ð»Ðµ Ð¼ÐµÑÑÑÐ½Ð¾Ð³Ð¾ â ÑÐ°Ðº Ð²ÐµÐ´ÑÑ ÑÐµÐ±Ñ Ð²ÑÐµ ÐºÐ¾Ð½ÐºÑÑÐµÐ½ÑÑ.
PLANS = {
    "1d":   (int(os.getenv("STARS_1D", "99")),    1,   "1 Ð´ÐµÐ½Ñ"),
    "7d":   (int(os.getenv("STARS_7D", "100")),   7,   "7 Ð´Ð½ÐµÐ¹"),
    "30d":  (int(os.getenv("STARS_30D", "250")),  30,  "30 Ð´Ð½ÐµÐ¹"),
    "90d":  (int(os.getenv("STARS_90D", "600")),  90,  "90 Ð´Ð½ÐµÐ¹"),
    "365d": (int(os.getenv("STARS_365D", "2000")),365, "365 Ð´Ð½ÐµÐ¹"),
}
NODES_OVERRIDE_PATH = os.getenv("NODES_OVERRIDE_PATH", "/data/nodes_override.json")
ROUTE_HEALTH = {"updated": 0, "rows": {}, "checks": 0}
ROUTE_PROBE_INTERVAL = int(os.getenv("ROUTE_PROBE_INTERVAL", "120"))



def _load_nodes():
    """ÐÐ¾Ð´Ñ = XRAY_NODES Ð¸Ð· env + Ð¿ÐµÑÐµÐºÑÑÑÐ¸Ñ Ð¸Ð· ÑÐ°Ð¹Ð»Ð° Ð½Ð° volume.

    Ð¤Ð°Ð¹Ð» Ð¿ÐµÑÐµÐºÑÑÑÐ¸Ð¹ Ð¿Ð¾Ð·Ð²Ð¾Ð»ÑÐµÑ Ð¼ÐµÐ½ÑÑÑ pbk/sid Ð¿ÑÐ¸ ÑÐ¾ÑÐ°ÑÐ¸Ð¸ ÐºÐ»ÑÑÐµÐ¹ Ð±ÐµÐ·
    Ð´ÐµÐ¿Ð»Ð¾Ñ Ð¸ Ð±ÐµÐ· Ð¿ÑÐ°Ð²ÐºÐ¸ Ð¿ÐµÑÐµÐ¼ÐµÐ½Ð½Ð¾Ð¹ Ð¾ÐºÑÑÐ¶ÐµÐ½Ð¸Ñ.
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

# ---------------- ÐÐ ----------------
def db():
    c = sqlite3.connect(DB_PATH); c.row_factory = sqlite3.Row; return c

def init_db():
    with db() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS users(
            uid INTEGER PRIMARY KEY, uuid TEXT, sub_until INTEGER DEFAULT 0,
            trial_until INTEGER DEFAULT 0, trial_used INTEGER DEFAULT 0,
            ref TEXT, invited INTEGER DEFAULT 0, created INTEGER,
            refunded INTEGER DEFAULT 0, node_pref TEXT DEFAULT '', provisioned INTEGER DEFAULT 0)""")
        # Ð¼Ð¸Ð³ÑÐ°ÑÐ¸Ñ: Ð´Ð¾Ð±Ð°Ð²Ð¸ÑÑ Ð½Ð¾Ð²ÑÐµ ÐºÐ¾Ð»Ð¾Ð½ÐºÐ¸ Ð² ÑÑÑÐµÑÑÐ²ÑÑÑÑÑ ÑÐ°Ð±Ð»Ð¸ÑÑ
        cols = {r[1] for r in c.execute("PRAGMA table_info(users)").fetchall()}
        for name, decl in (("node_pref", "TEXT DEFAULT ''"), ("provisioned", "INTEGER DEFAULT 0")):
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
        # ÐÑÐµÑÐµÐ´Ñ Ð¿ÑÐ±Ð»Ð¸ÐºÐ°ÑÐ¸Ð¹: ÐºÐ¾Ð½ÑÐµÐ½Ñ-Ð¼Ð°ÑÐ¸Ð½Ð°. ÐÐ´Ð¸Ð½ Ð¿Ð¾ÑÑ â Ð¾Ð´Ð¸Ð½ ÐºÐ°Ð½Ð°Ð».
        c.execute("""CREATE TABLE IF NOT EXISTS posts(
            id INTEGER PRIMARY KEY AUTOINCREMENT, channel TEXT, text TEXT,
            publish_at INTEGER, status TEXT DEFAULT 'queued',
            published_at INTEGER DEFAULT 0, created INTEGER)""")
        # ÐÑÑÐ¸Ð±ÑÑÐ¸Ñ Ð¸ÑÑÐ¾ÑÐ½Ð¸ÐºÐ¾Ð² ÑÑÐ°ÑÐ¸ÐºÐ°: uid -> ÐºÐ¾Ð´ Ð¸ÑÑÐ¾ÑÐ½Ð¸ÐºÐ° Ð¸Ð· deep-link.
        c.execute("""CREATE TABLE IF NOT EXISTS attrib(
            uid INTEGER PRIMARY KEY, src TEXT, ts INTEGER)""")
        # ÐÑÐ¾Ð¼Ð¾ÐºÐ¾Ð´Ñ: ÐºÐ¾Ð´ -> ÑÑÐ¾Ðº -> Ð»Ð¸Ð¼Ð¸Ñ Ð¿ÑÐ¸Ð¼ÐµÐ½ÐµÐ½Ð¸Ð¹. Ð¡Ð°Ð¼ ÐºÐ¾Ð´ Ð½Ðµ ÑÑÐ°Ð½Ð¸Ð¼, ÑÐ¾Ð»ÑÐºÐ¾ ÑÑÑ.
        c.execute("""CREATE TABLE IF NOT EXISTS promo_codes(
            id INTEGER PRIMARY KEY AUTOINCREMENT, code_hash TEXT UNIQUE,
            ptype TEXT, hours INTEGER, total INTEGER DEFAULT 1, used INTEGER DEFAULT 0,
            expires_at INTEGER DEFAULT 0, note TEXT DEFAULT '', created INTEGER)""")
        # ÐÐ°ÐºÐ°Ð·Ñ Ð¾Ð¿Ð»Ð°ÑÑ Ð² ÑÑÐ±Ð»ÑÑ (Ð²Ð½Ðµ Telegram).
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

# ---------------- ÐÐ¾Ð´Ð¿Ð¸ÑÐºÐ° ----------------
def node_link(n, uuid_, tag):
    """Ð¡ÑÑÐ»ÐºÐ° Ð½Ð° Ð½Ð¾Ð´Ñ. ÐÑÑÑÑÑÑÐ²ÑÑÑÐ¸Ðµ Ð¿Ð¾Ð»Ñ Ð½Ðµ Ð´Ð¾Ð»Ð¶Ð½Ñ ÑÐ¾Ð½ÑÑÑ Ð²ÑÐ´Ð°ÑÑ Ð¿Ð¾Ð´Ð¿Ð¸ÑÐºÐ¸."""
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
    total = left_days * 86400 * 1024 * 1024 * 10  # 10 ÐÐ±Ð¸Ñ/Ñ â Ð¿Ð¾ÑÐ¾Ð»Ð¾Ðº ÑÐ°ÑÐ¸ÑÐ°
    info = ("profile-title=" + base64.b64encode("Zashishchennyj dostup".encode()).decode() +
            f"\nsubscription-userinfo: upload=0; download=0; total={total}; expire={until}")
    return b64, info, links


def sub_url(uuid_):
    return f"https://{SUB_HOST}/sub/{uuid_}"

# ---------------- ÐÐ¾Ð³Ð¸ÐºÐ° Ð´Ð¾ÑÑÑÐ¿Ð° ----------------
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
    """Ð¡Ð¾Ð·Ð´Ð°ÑÑ ÐºÐ»Ð¸ÐµÐ½ÑÐ° Xray Ð½Ð° Ð½Ð¾Ð´Ð°Ñ Ð´Ð»Ñ Ð¿Ð¾Ð»ÑÐ·Ð¾Ð²Ð°ÑÐµÐ»Ñ. UUID = ÐµÐ³Ð¾ Ð»Ð¸ÑÐ½ÑÐ¹ uuid."""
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
    # ÐÑÐ¸Ð³Ð»Ð°ÑÑÐ½Ð½ÑÐ¹ Ð¿Ð¾Ð»ÑÑÐ°ÐµÑ +1 Ð´ÐµÐ½Ñ ÑÑÐ°Ð·Ñ. ÐÐ¾Ð½ÑÑ Ð¿ÑÐ¸Ð³Ð»Ð°ÑÐ¸Ð²ÑÐµÐ¼Ñ (+7 Ð´Ð½ÐµÐ¹ Ð·Ð° 3 Ð´ÑÑÐ·ÐµÐ¹)
    # Ð½Ð°ÑÐ¸ÑÐ»ÑÐµÑÑÑ Ð¿Ð¾ÑÐ»Ðµ Ð¿ÐµÑÐ²Ð¾Ð¹ Ð¾Ð¿Ð»Ð°ÑÑ Ð¿ÑÐ¸Ð³Ð»Ð°ÑÑÐ½Ð½Ð¾Ð³Ð¾ â Ð² on_pay.
    try:
        grant_days(uid, 1)
        log.info("ref bonus +1d to invitee uid=%s inviter=%s", uid, inv)
    except Exception as e:
        log.warning("ref invitee bonus failed: %s", e)

# ---------------- Ð¡ÐºÐ¾ÑÐ¾ÑÑÑ Ð´Ð¾ Ð½Ð¾Ð´ ----------------
async def probe_node(host, port=443, timeout=4.0, rounds=2):
    """TCP-ÑÑÐºÐ¾Ð¿Ð¾Ð¶Ð°ÑÐ¸Ðµ Ð´Ð¾ Ð½Ð¾Ð´Ñ: ÑÐµÐ¼ Ð¼ÐµÐ½ÑÑÐµ, ÑÐµÐ¼ Ð±ÑÑÑÑÐµÐµ Ð¼Ð°ÑÑÑÑÑ Ð¾Ñ ÑÐµÑÐ²ÐµÑÐ°."""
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

# ---------------- Ð¢ÐµÐºÑÑÑ ----------------
HELLO = ("<b>ÐÐ°ÑÐ¸ÑÑÐ½Ð½ÑÐ¹ Ð´Ð¾ÑÑÑÐ¿</b>\n\n"
         "ÐÐµÑÑÐ¾Ð½Ð°Ð»ÑÐ½Ð¾Ðµ ÑÐ¸ÑÑÐ¾Ð²Ð°Ð½Ð½Ð¾Ðµ Ð¿Ð¾Ð´ÐºÐ»ÑÑÐµÐ½Ð¸Ðµ Ðº ÑÐµÑÐ²ÐµÑÐ°Ð¼ ÑÐµÑÐ²Ð¸ÑÐ°: ÑÑÐ°Ð±Ð¸Ð»ÑÐ½ÑÐ¹ "
         "Ð·Ð°ÑÐ¸ÑÑÐ½Ð½ÑÐ¹ ÐºÐ°Ð½Ð°Ð» Ð² ÑÐµÑÑÑ, Ð³Ð´Ðµ Ð¾Ð±ÑÑÐ½ÑÐ¹ Ð¼Ð¾Ð±Ð¸Ð»ÑÐ½ÑÐ¹ Ð¸Ð½ÑÐµÑÐ½ÐµÑ ÑÐ°Ð±Ð¾ÑÐ°ÐµÑ Ð¿Ð»Ð¾ÑÐ¾.\n\n"
         "â¢ ÐÐ¿Ð»Ð°ÑÐ° Ð² Telegram Stars, Ð±ÐµÐ· ÐºÐ°ÑÑ\n"
         "â¢ Ð£ÑÑÐ°Ð½Ð¾Ð²ÐºÐ° Ð·Ð° Ð¼Ð¸Ð½ÑÑÑ, Ð±ÐµÐ· ÑÐµÐ³Ð¸ÑÑÑÐ°ÑÐ¸Ð¸\n"
         f"â¢ ÐÐµÑÐ¿Ð»Ð°ÑÐ½ÑÐ¹ ÑÑÐ¸Ð°Ð» {TRIAL_HOURS} Ñ ({TRIAL_GB} ÐÐ)\n\n"
         "ÐÐ°Ð¶Ð¼Ð¸ÑÐµ Â«ÐÐ¾Ð¿ÑÐ¾Ð±Ð¾Ð²Ð°ÑÑÂ», ÑÑÐ¾Ð±Ñ Ð½Ð°ÑÐ°ÑÑ.")

def kb_plans(uid=None):
    rows = [[InlineKeyboardButton(text=f"{name} â {stars} â­", callback_data=f"pay:{k}")]
            for k, (stars, _, name) in PLANS.items()]
    rows.append([InlineKeyboardButton(text="ð ÐÐ¾Ð¿ÑÐ¾Ð±Ð¾Ð²Ð°ÑÑ Ð±ÐµÑÐ¿Ð»Ð°ÑÐ½Ð¾", callback_data="trial")])
    rows.append([InlineKeyboardButton(text="ð³ ÐÐ¿Ð»Ð°ÑÐ¸ÑÑ ÐºÐ°ÑÑÐ¾Ð¹ (â½)", url=f"https://{SUB_HOST}/pay?uid={uid or ''}")])
    rows.append([InlineKeyboardButton(text="ð ÐÐ°Ðº Ð¿Ð¾Ð´ÐºÐ»ÑÑÐ¸ÑÑ (Ð±ÐµÐ· Telegram)", url=f"https://{SUB_HOST}/?uid={uid or ''}"),
                 InlineKeyboardButton(text="â¡ Ð¡ÐºÐ¾ÑÐ¾ÑÑÑ ÑÐµÑÐ²ÐµÑÐ¾Ð²", callback_data="speed")])
    # ÐÐµÑÑÐ¾Ð½Ð°Ð»ÑÐ½Ð°Ñ ÑÑÑÐ»ÐºÐ°: Ð¼ÐµÑÐºÐ° Ð¿ÑÐ¸Ð³Ð»Ð°ÑÐ¸Ð²ÑÐµÐ³Ð¾, ÑÑÐ¾Ð±Ñ Ð¿ÐµÑÐµÑÐ¾Ð´ Ð·Ð°ÑÑÐ¸ÑÐ°Ð»ÑÑ.
    invite_url = mira_ref.mira_link()
    try:
        if uid:
            invite_url = mira_ref.personal_link(uid)
    except Exception:
        pass
    rows.append([InlineKeyboardButton(text="ð¤ Mira â Ð±Ð¾Ð½ÑÑ %d Ð´Ð½." % mira_ref.MIRA_BONUS_DAYS,
                                     url=invite_url)])
    rows.append([InlineKeyboardButton(text="ð§¾ Ð§ÐµÐº (ÐÐÐ)", callback_data="receipt"),
                 InlineKeyboardButton(text="ð ÐÑÐµÑÑÐ° Ð¸ Ð¿ÑÐ°Ð²Ð¸Ð»Ð°", url=f"https://{SUB_HOST}/terms")])
    return InlineKeyboardMarkup(inline_keyboard=rows)

# ---------------- Ð Ð¾ÑÑÐµÑ ----------------
router = Router()

@router.message(Command("start"))
async def cmd_start(message, command: CommandObject):
    payload = (command.args or "").strip()
    if payload: register_ref(message.from_user.id, payload)
    # ÐÑÑÐ¸Ð±ÑÑÐ¸Ñ: ÐºÐ¾Ð´ Ð¸ÑÑÐ¾ÑÐ½Ð¸ÐºÐ° ÑÑÐ°ÑÐ¸ÐºÐ° Ð¸Ð· deep-link (?start=src_xxx).
    src = parse_src(payload)
    if src:
        try:
            with db() as c:
                c.execute("INSERT OR REPLACE INTO attrib(uid, src, ts) VALUES(?,?,?)",
                          (message.from_user.id, src, int(time.time())))
        except Exception as e:
            log.warning("attrib write failed: %s", e)
    # ÐÐ°ÑÑÐ½ÑÑÐºÐ° Mira: Ð¿ÑÐ¸ÑÐ¾Ð´ Ð¿Ð¾ ÑÑÑÐ»ÐºÐµ mira_<uid> -> ÑÑÑÑ Ð¿ÐµÑÐµÑÐ¾Ð´Ð° + Ð±Ð¾Ð½ÑÑÐ½ÑÐµ Ð´Ð½Ð¸.
    if mira_ref.is_mira_payload(payload):
        src = mira_ref.mira_src_uid(payload)
        if src and src != message.from_user.id:
            try:
                with db() as c:
                    if mira_ref.already_attributed(c, message.from_user.id):
                        log.info("mira attrib already counted uid=%s", message.from_user.id)
                    else:
                        mira_ref.record_attrib(c, message.from_user.id, src)
                        # ÐÐ½Ð¸ â Ð¿ÑÐ¸Ð³Ð»Ð°ÑÐ¸Ð²ÑÐµÐ¼Ñ (Ð¾Ð½ Ð¿ÑÐ¸Ð²ÑÐ» ÑÐµÐ»Ð¾Ð²ÐµÐºÐ°), Ð¿ÑÐ¸Ð³Ð»Ð°ÑÑÐ½Ð½Ð¾Ð¼Ñ â 1 Ð´ÐµÐ½Ñ.
                        grant_days(src, mira_ref.MIRA_BONUS_DAYS)
                        grant_days(message.from_user.id, mira_ref.MIRA_INVITEE_DAYS)
                        log.info("mira attrib uid=%s src=%s inviter +%sd, invitee +%sd",
                                 message.from_user.id, src, mira_ref.MIRA_BONUS_DAYS,
                                 mira_ref.MIRA_INVITEE_DAYS)
            except Exception as e:
                log.warning("mira attrib failed: %s", e)
    # Deep-link Ð¸Ð· Mini App: Â«ÐÑÐ¿Ð¸ÑÑ Ð¿Ð¾Ð´Ð¿Ð¸ÑÐºÑÂ» -> ÑÑÐ°Ð·Ñ ÑÑÑÑ Ð½Ð° Ð²ÑÐ±ÑÐ°Ð½Ð½ÑÐ¹ ÑÐ°ÑÐ¸Ñ
    if payload.startswith("buy_"):
        plan = payload[4:].split("_")[0]
        if plan in PLANS:
            await send_plan_invoice(message.from_user.id, plan, message)
            return
    await message.answer(HELLO, parse_mode=ParseMode.HTML, reply_markup=kb_plans(message.from_user.id))


async def send_plan_invoice(uid, plan, message, bot: Bot = None):
    """ÐÑÑÑÐ°Ð²Ð»ÑÐµÑ ÑÑÑÑ Stars Ð·Ð° ÑÐ°ÑÐ¸Ñ. ÐÐ±ÑÐ°Ñ ÑÐ¾ÑÐºÐ° Ð´Ð»Ñ ÐºÐ½Ð¾Ð¿Ð¾Ðº Ð¸ deep-link."""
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
        await message.answer("Ð­ÑÐ¾Ñ ÑÐ°ÑÐ¸Ñ ÑÐ¶Ðµ Ð¾Ð¿Ð»Ð°ÑÐµÐ½ â Ð²ÑÐ¾ÑÐ¾Ð¹ ÑÑÑÑ Ð²ÑÑÑÐ°Ð²Ð»ÑÑÑ Ð½Ðµ Ð±ÑÐ´Ñ.\n\n"
                             "ÐÐ¾Ð´Ð¿Ð¸ÑÐºÐ°:\n<code>{}</code>".format(sub_url(u["uuid"])), parse_mode=ParseMode.HTML)
        return
    if pending:
        await message.answer("Ð¡ÑÑÑ Ð½Ð° ÑÑÐ¾Ñ ÑÐ°ÑÐ¸Ñ ÑÐ¶Ðµ Ð²ÑÑÑÐ°Ð²Ð»ÐµÐ½ Ð¸ Ð¶Ð´ÑÑ Ð¾Ð¿Ð»Ð°ÑÑ. ÐÑÐ¾Ð²ÐµÑÑÑÐµ ÑÐ¾Ð¾Ð±ÑÐµÐ½Ð¸Ñ Ñ Ð¾Ð¿Ð»Ð°ÑÐ¾Ð¹.")
        return
    with db() as c:
        c.execute("INSERT INTO invoices(uid,plan,stars,ts,status) VALUES(?,?,?,?,?)",
                  (uid, plan, stars, now, "sent"))
    b = bot or globals().get("bot")
    await b.send_invoice(
        chat_id=uid,
        title=name,
        description=f"ÐÐ¾ÑÑÑÐ¿ {name} Ðº Ð·Ð°ÑÐ¸ÑÑÐ½Ð½Ð¾Ð¼Ñ ÐºÐ°Ð½Ð°Ð»Ñ",
        payload=f"vpn_{plan}_{uid}",
        provider_token="",
        currency="XTR",
        prices=[LabeledPrice(label=f"{name} Ð´Ð¾ÑÑÑÐ¿Ð°", amount=stars)],
    )

RUB_PER_STAR = float(os.getenv("RUB_PER_STAR", "1.2"))  # ÐºÑÑÑ Stars -> ÑÑÐ±Ð»Ñ Ð´Ð»Ñ ÑÐµÐºÐ° ÐÐÐ


async def cb_receipt_simple(message, bot: Bot):
    """ÐÐ°ÑÐ²ÐºÐ° Ð½Ð° ÑÐµÐº ÐÐÐ: ÑÑÐ¾Ð´Ð¸Ñ Ð°Ð´Ð¼Ð¸Ð½Ð¸ÑÑÑÐ°ÑÐ¾ÑÑ, ÑÐµÐº ÑÐ¾ÑÐ¼Ð¸ÑÑÐµÑÑÑ Ð²ÑÑÑÐ½ÑÑ."""
    uid = message.from_user.id
    u = get_user(uid)
    st, until = state_of(u)
    if st == "none":
        await message.answer("Ð¡Ð½Ð°ÑÐ°Ð»Ð° Ð½ÑÐ¶Ð½Ð° Ð¾Ð¿Ð»Ð°ÑÐ° â Ð·Ð°ÑÐ²ÐºÐ° Ð½Ð° ÑÐµÐº Ð¿Ð¾ÑÐ²Ð¸ÑÑÑ Ð¿Ð¾ÑÐ»Ðµ Ð¾Ð¿Ð»Ð°ÑÑ ÑÐ°ÑÐ¸ÑÐ°.",
                             parse_mode=ParseMode.HTML); return
    with db() as c:
        rows = c.execute("SELECT plan, stars, ts FROM payments WHERE uid=? AND status='paid' "
                         "ORDER BY ts DESC LIMIT 10", (uid,)).fetchall()
    if not rows:
        await message.answer("ÐÐ¿Ð»Ð°Ñ Ð¿Ð¾ÐºÐ° Ð½Ðµ Ð±ÑÐ»Ð¾ â Ð·Ð°ÑÐ²ÐºÐ° Ð½Ð° ÑÐµÐº Ð¿Ð¾ÑÐ²Ð¸ÑÑÑ Ð¿Ð¾ÑÐ»Ðµ Ð¾Ð¿Ð»Ð°ÑÑ ÑÐ°ÑÐ¸ÑÐ°.",
                             parse_mode=ParseMode.HTML); return
    total_stars = sum(r["stars"] for r in rows)
    total_rub = total_stars * RUB_PER_STAR
    plan = rows[0]["plan"]
    await bot.send_message(ADMIN_ID, (
        "<b>ÐÐ°ÑÐ²ÐºÐ° Ð½Ð° ÑÐµÐº ÐÐÐ</b>\n"
        f"Telegram ID: {uid}\n"
        f"ÐÐ»Ð°ÑÐµÐ»ÑÑÐ¸Ðº: {u.get('name') or 'â'}\n"
        f"Ð¢Ð°ÑÐ¸Ñ: {plan}\n"
        f"Ð¡ÑÐ¼Ð¼Ð°: {total_stars} â­ = {total_rub:.2f} â½\n"
        f"ÐÐ¿Ð»Ð°Ñ: {len(rows)}\n"
        f"ÐÐµÑÐ¸Ð¾Ð´ Ð´Ð¾: {time.strftime('%d.%m.%Y', time.localtime(until))}\n\n"
        f"Ð§ÐµÐº ÑÐ¾ÑÐ¼Ð¸ÑÑÐµÑÑÑ ÑÐµÑÐµÐ· Â«ÐÐ¾Ð¹ Ð½Ð°Ð»Ð¾Ð³Â» Ð½Ð° ÐÐÐ Ð¸ÑÐ¿Ð¾Ð»Ð½Ð¸ÑÐµÐ»Ñ. Ð¡ÑÐ°ÑÑÑ: Ð² ÑÐ°Ð±Ð¾ÑÐµ."),
        parse_mode=ParseMode.HTML)
    await message.answer("ÐÐ°ÑÐ²ÐºÐ° Ð½Ð° ÑÐµÐº Ð¾ÑÐ¿ÑÐ°Ð²Ð»ÐµÐ½Ð°. Ð§ÐµÐº (ÐÐÐ) Ð±ÑÐ´ÐµÑ Ð²ÑÐ´Ð°Ð½ Ð² Ð¿Ð¾Ð´Ð´ÐµÑÐ¶ÐºÑ.",
                         parse_mode=ParseMode.HTML)


@router.callback_query(F.data == "support")
async def cb_support(call):
    """ÐÐ½Ð¾Ð¿ÐºÐ° Ð¿Ð¾Ð´Ð´ÐµÑÐ¶ÐºÐ¸: Ð²ÐµÐ´ÑÑ Ð² ÑÐ°Ñ ÑÐ°Ð¿Ð¿Ð¾ÑÑÐ° Ð¸ Ð² Ð»Ð¸Ð´-Ð¼Ð°Ð³Ð½Ð¸Ñ Ñ ÑÐ°Ð·Ð±Ð¾ÑÐ¾Ð¼."""
    await call.answer()
    su = SUPPORT_USER or os.getenv("BOT_USERNAME", "zashishchenny_dostup_bot")
    await call.message.answer(
        "<b>ÐÐ¾Ð´Ð´ÐµÑÐ¶ÐºÐ°</b>\n\n"
        "ÐÐ°Ð¿Ð¸ÑÐ¸ÑÐµ, ÑÑÐ¾ Ð¿ÑÐ¾Ð¸Ð·Ð¾ÑÐ»Ð¾: ÑÑÑÑÐ¾Ð¹ÑÑÐ²Ð¾, ÑÐµÑÑ (Wi-Fi Ð¸Ð»Ð¸ Ð¼Ð¾Ð±Ð¸Ð»ÑÐ½Ð°Ñ), "
        "Ð²Ð¾ ÑÐºÐ¾Ð»ÑÐºÐ¾ Ð¸ ÑÑÐ¾ Ð¿Ð¾ÐºÐ°Ð·ÑÐ²Ð°ÐµÑ Ð¿ÑÐ¸Ð»Ð¾Ð¶ÐµÐ½Ð¸Ðµ.\n\n"
        f"Ð§Ð°Ñ Ð¿Ð¾Ð´Ð´ÐµÑÐ¶ÐºÐ¸: @{su}\n\n"
        "ÐÐ¾ÐºÐ° Ð¶Ð´ÑÑÐµ â Ð¿Ð°Ð¼ÑÑÐºÐ° Â«Ð·Ð½Ð°ÑÐ¾Ðº Ð³Ð¾ÑÐ¸Ñ, Ð° ÑÑÐ°ÑÐ¸ÐºÐ° Ð½ÐµÑÂ»: /lead diagnostics",
        parse_mode=ParseMode.HTML)


@router.callback_query(F.data == "receipt")
async def cb_receipt(call, bot: Bot):
    await call.answer("ÐÐ°ÑÐ²ÐºÐ° Ð¾ÑÐ¿ÑÐ°Ð²Ð»ÐµÐ½Ð°")
    await cb_receipt_simple(call.message, bot)


@router.message(Command("receipt"))
async def cmd_receipt(message, bot: Bot):
    """ÐÐ°ÑÐ²ÐºÐ° Ð½Ð° ÑÐµÐº ÐÐÐ."""
    await cb_receipt_simple(message, bot)


@router.message(Command("my"))
async def cmd_my(message):
    u = get_user(message.from_user.id)
    st, until = state_of(u)
    if st == "none":
        u = get_user(message.from_user.id)
        was_trial = bool(u.get("trial_used"))
        head = ("ÐÑÐ¾Ð±Ð½ÑÐ¹ Ð¿ÐµÑÐ¸Ð¾Ð´ Ð·Ð°Ð²ÐµÑÑÑÐ½ â Ð´Ð¾ÑÑÑÐ¿ Ð¾ÑÐºÐ»ÑÑÑÐ½.\n\n"
                if was_trial else "ÐÐ¾ÑÑÑÐ¿Ð° Ð¿Ð¾ÐºÐ° Ð½ÐµÑ.\n\n")
        await message.answer(head + "ÐÑÐ¾Ð´Ð»Ð¸ÑÐµ Ð´Ð¾ÑÑÑÐ¿ â Ð¿Ð¾Ð´Ð¿Ð¸ÑÐºÐ° Ð¸ Ð¼Ð°ÑÑÑÑÑÑ Ð¾ÑÑÐ°ÑÑÑÑ ÑÐµÐ¼Ð¸ Ð¶Ðµ.",
                             parse_mode=ParseMode.HTML, reply_markup=kb_plans(message.from_user.id)); return
    days = max(0, (until - int(time.time())) // 86400)
    label = "ÐÐ¿Ð»Ð°ÑÐµÐ½Ð½Ð°Ñ Ð¿Ð¾Ð´Ð¿Ð¸ÑÐºÐ°" if st == "active" else "ÐÑÐ¾Ð±Ð½ÑÐ¹ Ð¿ÐµÑÐ¸Ð¾Ð´"
    await message.answer(
        f"<b>{label}</b>\nÐÑÑÐ°Ð»Ð¾ÑÑ: {days} Ð´Ð½. (Ð´Ð¾ {time.strftime('%d.%m.%Y', time.localtime(until))})\n\n"
        f"Ð¡ÑÑÐ»ÐºÐ°-Ð¿Ð¾Ð´Ð¿Ð¸ÑÐºÐ°:\n<code>{sub_url(u['uuid'])}</code>\n\n"
        "ÐÐ¼Ð¿Ð¾ÑÑÐ¸ÑÑÐ¹ÑÐµ ÐµÑ Ð² ÐºÐ»Ð¸ÐµÐ½Ñ: Happ / v2rayNG / Streisand / NekoBox â Â«ÐÐ¾Ð´Ð¿Ð¸ÑÐºÐ¸Â» â Â«+Â».",
        parse_mode=ParseMode.HTML,
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="ð ÐÑÐºÑÑÑÑ Ð² ÐºÐ»Ð¸ÐµÐ½ÑÐµ", url=f"https://{SUB_HOST}/open-client?uid={u['uuid']}&url={sub_url(u['uuid'])}")],
            [InlineKeyboardButton(text="ð³ Ð¢Ð°ÑÐ¸ÑÑ Ð¸ Ð¾Ð¿Ð»Ð°ÑÐ°", url=f"https://{SUB_HOST}/app")],
            [InlineKeyboardButton(text="â¡ ÐÑÐ¾Ð²ÐµÑÐ¸ÑÑ ÑÐºÐ¾ÑÐ¾ÑÑÑ", callback_data="speed"),
             InlineKeyboardButton(text="ð§¾ Ð§ÐµÐº (ÐÐÐ)", callback_data="receipt")],
            [InlineKeyboardButton(text="ð¢ ÐÐ°Ð½Ð°Ð» ÑÐµÑÐ²Ð¸ÑÐ°", url=CHANNEL_URL)],
        ]))

@router.message(Command("reprovision"))
async def cmd_reprovision(message):
    """ÐÐµÑÐµÑÐ¾Ð·Ð´Ð°ÑÑ ÐºÐ»Ð¸ÐµÐ½ÑÐ° Xray (ÐµÑÐ»Ð¸ ÑÐµÑÐ²ÐµÑ ÑÐ±ÑÐ¾ÑÐ¸Ð» ÐºÐ¾Ð½ÑÐ¸Ð³)."""
    if message.from_user.id != ADMIN_ID:
        await message.answer("ÐÐµÐ´Ð¾ÑÑÐ°ÑÐ¾ÑÐ½Ð¾ Ð¿ÑÐ°Ð²."); return
    set_user(message.from_user.id, provisioned=0)
    ok = await provision(message.from_user.id)
    await message.answer("ÐÐµÑÐµÑÐ¾Ð·Ð´Ð°Ð½Ð¾." if ok else "ÐÐµ Ð¿Ð¾Ð»ÑÑÐ¸Ð»Ð¾ÑÑ â Ð¿ÑÐ¾Ð²ÐµÑÑÑÐµ /api/nodes.",
                         parse_mode=ParseMode.HTML)

@router.message(Command("speed"))
async def cmd_speed(message):
    await message.answer("ÐÐ°Ð¼ÐµÑÑÑ ÑÐºÐ¾ÑÐ¾ÑÑÑ Ð´Ð¾ ÑÐµÑÐ²ÐµÑÐ¾Ð²â¦")
    rows = await rank_nodes()
    lines = []
    for i, r in enumerate(rows, 1):
        mark = "ð" if i == 1 else " "
        val = f"{r['ms']} Ð¼Ñ" if r["ms"] is not None else "Ð½ÐµÑ Ð¾ÑÐ²ÐµÑÐ°"
        lines.append(f"{mark} {i}. <b>{html.escape(r['name'])}</b> â {val}")
    best = rows[0]["name"] if rows else ""
    cur = (get_user(message.from_user.id).get("node_pref") or "")
    tail = ("\n\nÐÑÑÑÑÐµÐµ Ð²ÑÐµÐ³Ð¾ Ð¾ÑÐ²ÐµÑÐ°ÐµÑ: <b>" + html.escape(best) + "</b>.\n"
            "ÐÐ°Ð¼ÐµÑ Ð¸Ð´ÑÑ Ñ ÑÐµÑÐ²ÐµÑÐ°, Ð¿Ð¾ÑÑÐ¾Ð¼Ñ Ð¾ÑÐºÐ»Ð¸Ðº Ñ Ð²Ð°Ñ Ð¼Ð¾Ð¶ÐµÑ Ð¾ÑÐ»Ð¸ÑÐ°ÑÑÑÑ.\n"
            "Ð§ÑÐ¾Ð±Ñ Ð·Ð°ÐºÑÐµÐ¿Ð¸ÑÑ ÑÑÐ¾Ñ Ð¼Ð°ÑÑÑÑÑ: /node " + best)
    if cur:
        tail += "\nÐ¡ÐµÐ¹ÑÐ°Ñ Ð·Ð°ÐºÑÐµÐ¿Ð»ÑÐ½: <b>" + html.escape(cur) + "</b>"
    await message.answer("ÐÐ°Ð´ÐµÑÐ¶ÐºÐ° Ð´Ð¾ ÑÐµÑÐ²ÐµÑÐ¾Ð²:\n" + "\n".join(lines) + tail,
                         parse_mode=ParseMode.HTML)

@router.message(Command("status"))
async def cmd_status(message):
    """Ð¡ÑÐ°ÑÑÑ Ð¼Ð°ÑÑÑÑÑÐ¾Ð² + Ð³Ð¾ÑÐ¾Ð²ÑÐµ ÑÑÑÐ»ÐºÐ¸ + Ð¿Ð¾Ð´ÑÐºÐ°Ð·ÐºÐ° Ð¿ÑÐ¾ ÐºÐ¾Ð½ÑÐ»Ð¸ÐºÑ VPN."""
    u = get_user(message.from_user.id)
    rows = await rank_nodes()
    alive = [r for r in rows if r.get("ms") is not None]
    if not alive:
        await message.answer("ÐÐ°ÑÑÑÑÑÑ Ð²ÑÐµÐ¼ÐµÐ½Ð½Ð¾ Ð½Ðµ Ð¾ÑÐ²ÐµÑÐ°ÑÑ Ð½Ð° Ð·Ð°Ð¼ÐµÑ. Ð£Ð¶Ðµ Ð¿ÑÐ¾Ð²ÐµÑÑÐµÐ¼.")
        return
    nodes = ordered_nodes(message.from_user.id)
    best = alive[0]
    lines = [f"Ð¡ÐµÑÐ²Ð¸Ñ ÑÐ°Ð±Ð¾ÑÐ°ÐµÑ. ÐÑÑÑÐ¸Ð¹ Ð¼Ð°ÑÑÑÑÑ: <b>{html.escape(str(best.get('name')))}</b> â {best['ms']} Ð¼Ñ",
             f"ÐÑÐµÐ³Ð¾ Ð¼Ð°ÑÑÑÑÑÐ¾Ð²: {len(rows)}, Ð¶Ð¸Ð²ÑÑ: {len(alive)}"]
    links = []
    for n in nodes[:3]:
        l = node_link(n, u["uuid"], str(n.get("name")))
        if l: links.append((str(n.get("name")), l))
    if links:
        lines.append("\n<b>ÐÐ¾ÑÐ¾Ð²ÑÐµ ÑÑÑÐ»ÐºÐ¸ (Ð½Ð°Ð¶Ð¼Ð¸ Ð¸ Ð²ÑÑÐ°Ð²Ñ Ð² ÐºÐ»Ð¸ÐµÐ½Ñ):</b>")
        for name, l in links:
            lines.append(f"â¢ {html.escape(name)}\n<code>{html.escape(l)}</code>")
    lines.append("\n<b>ÐÐ°Ð¶Ð½Ð¾:</b> Ð²ÑÐºÐ»ÑÑÐ¸ÑÐµ Ð´ÑÑÐ³Ð¸Ðµ VPN (ProtonVPN Ð¸ Ñ.Ð¿.) â Ð´Ð²Ð° VPN Ð¾Ð´Ð½Ð¾Ð²ÑÐµÐ¼ÐµÐ½Ð½Ð¾ Ð½Ðµ ÑÐ°Ð±Ð¾ÑÐ°ÑÑ, "
                 "Ð¸ ÑÑÐ°ÑÐ¸Ðº Ð¿Ð¾Ð¹Ð´ÑÑ Ð¼Ð¸Ð¼Ð¾ Ð½Ð°ÑÐµÐ³Ð¾ ÑÐµÑÐ²ÐµÑÐ°.")
    lines.append("ÐÐ¾ÑÑÐ´Ð¾Ðº: Ð²ÐºÐ»ÑÑÐ¸ÑÐµ VPN Ð² ÐºÐ»Ð¸ÐµÐ½ÑÐµ â Ð´Ð¾Ð¶Ð´Ð¸ÑÐµÑÑ ÑÑÐ°ÑÑÑÐ° Â«Ð¿Ð¾Ð´ÐºÐ»ÑÑÐµÐ½Ð¾Â» â Ð¿Ð¾ÑÐ¾Ð¼ Ð¾ÑÐºÑÑÐ²Ð°Ð¹ÑÐµ Telegram.")
    await message.answer("\n".join(lines), parse_mode=ParseMode.HTML,
                         disable_web_page_preview=True)


@router.message(Command("connect"))
async def cmd_connect(message):
    """ÐÐ¾ÑÐ¾Ð²Ð°Ñ ÑÑÑÐ»ÐºÐ° Ð½Ð° Ð»ÑÑÑÐ¸Ð¹ Ð¼Ð°ÑÑÑÑÑ + ÐºÐ½Ð¾Ð¿ÐºÐ° Ð¸Ð¼Ð¿Ð¾ÑÑÐ° Ð² ÐºÐ»Ð¸ÐµÐ½Ñ."""
    u = get_user(message.from_user.id)
    st, until = state_of(u)
    if st == "none":
        await message.answer("ÐÐ¾ÑÑÑÐ¿Ð° Ð¿Ð¾ÐºÐ° Ð½ÐµÑ. ÐÐ°Ð¶Ð¼Ð¸ÑÐµ Â«ÐÐ¾Ð¿ÑÐ¾Ð±Ð¾Ð²Ð°ÑÑÂ» Ð¸Ð»Ð¸ Ð²ÑÐ±ÐµÑÐ¸ÑÐµ ÑÐ°ÑÐ¸Ñ.",
                             parse_mode=ParseMode.HTML, reply_markup=kb_plans(message.from_user.id)); return
    nodes = ordered_nodes(message.from_user.id)
    rows = {r.get("name"): r for r in await rank_nodes()}
    nodes.sort(key=lambda n: (rows.get(n.get("name"), {}).get("ms") or 9999))
    n = nodes[0]
    link = node_link(n, u["uuid"], str(n.get("name")))
    ms = rows.get(n.get("name"), {}).get("ms")
    sub = sub_url(u["uuid"])
    await message.answer(
        f"<b>ÐÐ¾Ð´ÐºÐ»ÑÑÐµÐ½Ð¸Ðµ Ð² Ð¾Ð´Ð½Ð¾ ÐºÐ°ÑÐ°Ð½Ð¸Ðµ</b>\n\n"
        f"ÐÐ°ÑÑÑÑÑ: <b>{html.escape(str(n.get('name')))}</b>{(' â ' + str(ms) + ' Ð¼Ñ') if ms else ''}\n\n"
        f"<code>{html.escape(link)}</code>\n\n"
        "ÐÑÐ»Ð¸ Ð² ÐºÐ»Ð¸ÐµÐ½ÑÐµ ÐµÑÑÑ Â«ÐÐ¼Ð¿Ð¾ÑÑ Ð¿Ð¾Ð´Ð¿Ð¸ÑÐºÐ¸ Ð¸Ð· ÑÑÑÐ»ÐºÐ¸Â» â Ð¸ÑÐ¿Ð¾Ð»ÑÐ·ÑÐ¹ÑÐµ ÐµÑ, Ð² Ð½ÐµÐ¹ Ð²ÑÐµ Ð¼Ð°ÑÑÑÑÑÑ:\n"
        f"<code>{html.escape(sub)}</code>\n\n"
        "<b>ÐÐµÑÐµÐ´ Ð²ÐºÐ»ÑÑÐµÐ½Ð¸ÐµÐ¼ Ð²ÑÐºÐ»ÑÑÐ¸ÑÐµ ProtonVPN Ð¸ Ð´ÑÑÐ³Ð¸Ðµ VPN</b> â Ð¸Ð½Ð°ÑÐµ ÑÑÐ°ÑÐ¸Ðº Ð¿Ð¾Ð¹Ð´ÑÑ Ð¼Ð¸Ð¼Ð¾.",
        parse_mode=ParseMode.HTML, disable_web_page_preview=True,
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="ð ÐÑÐºÑÑÑÑ Ð² ÐºÐ»Ð¸ÐµÐ½ÑÐµ", url=f"https://{SUB_HOST}/open-client?uid={u['uuid']}&url={sub}")],
        ]))


@router.message(Command("device"))
async def cmd_device(message):
    """ÐÑÐ¸Ð²ÑÐ·Ð°ÑÑ Ð½Ð°Ñ Android-ÐºÐ»Ð¸ÐµÐ½Ñ Ðº Ð°ÐºÐºÐ°ÑÐ½ÑÑ Ð¾Ð´Ð½Ð¸Ð¼ Ð½Ð°Ð¶Ð°ÑÐ¸ÐµÐ¼."""
    tok = device_token(message.from_user.id)
    cfg_url = f"https://{SUB_HOST}/api/client-config?device={tok}"
    await message.answer(
        "<b>ÐÐ°Ñ ÐºÐ»Ð¸ÐµÐ½Ñ Ð´Ð»Ñ Android</b>\n\n"
        "Ð£ÑÑÐ°Ð½Ð¾Ð²Ð¸ÑÐµ APK, Ð·Ð°ÑÐµÐ¼ Ð½Ð°Ð¶Ð¼Ð¸ÑÐµ Â«ÐÑÐºÑÑÑÑ Ð¸ Ð¿ÑÐ¸Ð²ÑÐ·Ð°ÑÑÂ». ÐÑÐ¸Ð»Ð¾Ð¶ÐµÐ½Ð¸Ðµ Ð¿Ð¾Ð»ÑÑÐ¸Ñ ÐºÐ¾Ð½ÑÐ¸Ð³ÑÑÐ°ÑÐ¸Ñ, "
        "ÑÐ°Ð¼Ð¾ Ð¿ÑÐ¾Ð²ÐµÑÐ¸Ñ Ð¼Ð°ÑÑÑÑÑÑ Ð¸ Ð²ÑÐ±ÐµÑÐµÑ ÑÐ°Ð±Ð¾ÑÐ¸Ð¹.\n\n"
        f"Ð ÐµÐ·ÐµÑÐ²Ð½Ð°Ñ ÑÑÑÐ»ÐºÐ° ÐºÐ¾Ð½ÑÐ¸Ð³ÑÑÐ°ÑÐ¸Ð¸:\n<code>{cfg_url}</code>",
        parse_mode=ParseMode.HTML, disable_web_page_preview=True,
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="ð¥ Ð¡ÐºÐ°ÑÐ°ÑÑ APK", url=f"https://{SUB_HOST}/download")],
            [InlineKeyboardButton(text="ð¡ ÐÑÐºÑÑÑÑ Ð¸ Ð¿ÑÐ¸Ð²ÑÐ·Ð°ÑÑ", url=f"https://{SUB_HOST}/open-app?device={tok}")],
            [InlineKeyboardButton(text="ð ÐÑÑÐ³Ð¸Ðµ ÑÑÑÑÐ¾Ð¹ÑÑÐ²Ð°", url=f"https://{SUB_HOST}/open-client?uid={message.from_user.id}")],
        ]))

@router.message(Command("payments"))
async def cmd_payments(message, bot: Bot):
    """ÐÐ´Ð¼Ð¸Ð½-ÑÐ²Ð¾Ð´ÐºÐ° Ð¿Ð¾ Ð¾Ð¿Ð»Ð°ÑÐ°Ð¼ Ð¸ ÐºÐ»Ð¸ÐµÐ½ÑÐ°Ð¼."""
    if message.from_user.id != ADMIN_ID:
        await message.answer("ÐÐµÐ´Ð¾ÑÑÐ°ÑÐ¾ÑÐ½Ð¾ Ð¿ÑÐ°Ð²."); return
    with db() as c:
        paid = c.execute("SELECT COUNT(*) n, COALESCE(SUM(stars),0) s FROM payments WHERE status='paid'").fetchone()
        ref = c.execute("SELECT COUNT(*) n, COALESCE(SUM(stars),0) s FROM payments WHERE status='refunded'").fetchone()
        usr = c.execute("SELECT COUNT(*) n FROM users").fetchone()
        act = c.execute("SELECT COUNT(*) n FROM users WHERE sub_until>?", (int(time.time()),)).fetchone()
    await message.answer(
        "ÐÐ¿Ð»Ð°ÑÑ: <b>{}</b> Ð½Ð° <b>{}</b> â­\nÐÐ¾Ð·Ð²ÑÐ°ÑÑ: {} Ð½Ð° {} â­\nÐÐ¾Ð»ÑÐ·Ð¾Ð²Ð°ÑÐµÐ»ÐµÐ¹: {} (Ñ Ð°ÐºÑÐ¸Ð²Ð½Ð¾Ð¹ Ð¿Ð¾Ð´Ð¿Ð¸ÑÐºÐ¾Ð¹: {})"
        .format(paid["n"], paid["s"], ref["n"], ref["s"], usr["n"], act["n"]),
        parse_mode=ParseMode.HTML)

@router.message(Command("boost"))
async def cmd_boost(message, bot: Bot):
    """Ð ÐµÐ¶Ð¸Ð¼ ÑÑÐ°Ð±Ð¸Ð»ÑÐ½Ð¾Ð³Ð¾ Ð¿Ð¾Ð´ÐºÐ»ÑÑÐµÐ½Ð¸Ñ: ÐºÐ¾ÑÐ¾ÑÐºÐ°Ñ Ð¸Ð½ÑÑÑÑÐºÑÐ¸Ñ + ÑÐ¾ÑÑÐ¾ÑÐ½Ð¸Ðµ Ð¼Ð°ÑÑÑÑÑÐ¾Ð²."""
    rows = await rank_nodes()
    alive = [r for r in rows if r.get("ms") is not None]
    if alive:
        head = "ÐÐ»Ð¸Ð¶Ð°Ð¹ÑÐ¸Ð¹ Ð¼Ð°ÑÑÑÑÑ: <b>{}</b> â {} Ð¼Ñ".format(html.escape(alive[0]["name"]), alive[0]["ms"])
        if len(alive) > 1:
            head += "\nÐ ÐµÐ·ÐµÑÐ²: <b>{}</b> â {} Ð¼Ñ".format(html.escape(alive[1]["name"]), alive[1]["ms"])
    else:
        head = "ÐÐ°ÑÑÑÑÑÑ Ð²ÑÐµÐ¼ÐµÐ½Ð½Ð¾ Ð½Ðµ Ð¾ÑÐ²ÐµÑÐ°ÑÑ Ð½Ð° Ð·Ð°Ð¼ÐµÑ â ÑÑÐ¾ Ð½Ðµ Ð·Ð½Ð°ÑÐ¸Ñ, ÑÑÐ¾ ÑÐµÑÐ²Ð¸Ñ ÑÐ¿Ð°Ð»."
    await message.answer(
        "<b>Ð¡ÑÐ°Ð±Ð¸Ð»ÑÐ½Ð¾Ðµ Ð¿Ð¾Ð´ÐºÐ»ÑÑÐµÐ½Ð¸Ðµ</b>\n\n"
        "1. ÐÐ¾Ð±Ð°Ð²ÑÑÐµ Ð¿Ð¾Ð´Ð¿Ð¸ÑÐºÑ Ð² VPN-ÐºÐ»Ð¸ÐµÐ½Ñ (Ð¾Ð´Ð¸Ð½ ÑÐ°Ð·).\n"
        "2. ÐÑÐ¸ Ð¿Ð»Ð¾ÑÐ¾Ð¹ Ð¼Ð¾Ð±Ð¸Ð»ÑÐ½Ð¾Ð¹ ÑÐµÑÐ¸ ÑÐ½Ð°ÑÐ°Ð»Ð° Ð²ÐºÐ»ÑÑÐ¸ÑÐµ VPN-ÐºÐ»Ð¸ÐµÐ½Ñ.\n"
        "3. ÐÐ¾Ð¶Ð´Ð¸ÑÐµÑÑ Ð¿Ð¾Ð´ÐºÐ»ÑÑÐµÐ½Ð¸Ñ Ð¸ ÑÐ¾Ð»ÑÐºÐ¾ Ð¿Ð¾ÑÐ¾Ð¼ Ð¾ÑÐºÑÑÐ²Ð°Ð¹ÑÐµ Telegram.\n\n"
        + head +
        "\n\nÐÑÐ»Ð¸ Telegram Ð½Ðµ Ð¾ÑÐºÑÑÐ²Ð°ÐµÑÑÑ â Ð¸Ð¼Ð¿Ð¾ÑÑÐ¸ÑÑÐ¹ÑÐµ ÐºÐ¾Ð½ÑÐ¸Ð³ Ð¿Ð¾ Ð¿ÑÑÐ¼Ð¾Ð¹ HTTPS-ÑÑÑÐ»ÐºÐµ:\n<code>{}</code>"
        .format(sub_url(get_user(message.from_user.id)["uuid"])),
        parse_mode=ParseMode.HTML)

@router.message(Command("node"))
async def cmd_node(message, command: CommandObject):
    arg = (command.args or "").strip()
    names = [n.get("name") for n in _load_nodes()]
    if not arg:
        rows = await rank_nodes()
        lines = [f"{i}. {html.escape(r['name'])} â {r['ms'] if r['ms'] is not None else 'â'} Ð¼Ñ"
                 for i, r in enumerate(rows, 1)]
        await message.answer("ÐÐ¾ÑÑÑÐ¿Ð½ÑÐµ ÑÐµÑÐ²ÐµÑÑ:\n" + "\n".join(lines) +
                             "\n\nÐÑÐ±ÑÐ°ÑÑ: /node <Ð¸Ð¼Ñ>", parse_mode=ParseMode.HTML); return
    match = next((n for n in names if n.lower() == arg.lower() or n.lower().startswith(arg.lower())), None)
    if not match:
        await message.answer("Ð¢Ð°ÐºÐ¾Ð³Ð¾ ÑÐµÑÐ²ÐµÑÐ° Ð½ÐµÑ. ÐÐ¾ÑÑÑÐ¿Ð½ÑÐµ: " + ", ".join(names)); return
    set_user(message.from_user.id, node_pref=match)
    u = get_user(message.from_user.id)
    await message.answer("ÐÐ¾ÑÐ¾Ð²Ð¾, Ð¿ÐµÑÐ²ÑÐ¼ Ð² Ð¿Ð¾Ð´Ð¿Ð¸ÑÐºÐµ ÑÐµÐ¿ÐµÑÑ: <b>" + html.escape(match) + "</b>\n\n"
                         "ÐÐ±Ð½Ð¾Ð²Ð¸ÑÐµ Ð¿Ð¾Ð´Ð¿Ð¸ÑÐºÑ Ð² ÐºÐ»Ð¸ÐµÐ½ÑÐµ, ÑÑÐ¾Ð±Ñ ÑÑÐ°Ð±Ð¾ÑÐ°Ð»Ð¾.",
                         parse_mode=ParseMode.HTML)

@router.callback_query(F.data == "trial")
async def cb_trial(call):
    until = start_trial(call.from_user.id)
    if not until:
        await call.answer("Ð¢ÑÐ¸Ð°Ð» ÑÐ¶Ðµ Ð¸ÑÐ¿Ð¾Ð»ÑÐ·Ð¾Ð²Ð°Ð½.", show_alert=True); return
    u = get_user(call.from_user.id)
    await call.answer("Ð¢ÑÐ¸Ð°Ð» Ð°ÐºÑÐ¸Ð²Ð¸ÑÐ¾Ð²Ð°Ð½", show_alert=True)
    if not await provision(call.from_user.id):
        await call.message.answer("â ï¸ ÐÐµ ÑÐ´Ð°Ð»Ð¾ÑÑ Ð·Ð°Ð²ÐµÑÑÐ¸ Ð¿Ð¾Ð´ÐºÐ»ÑÑÐµÐ½Ð¸Ðµ Ð½Ð° ÑÐµÑÐ²ÐµÑÐµ â Ð¿Ð¾Ð¿ÑÐ¾Ð±ÑÐ¹ÑÐµ ÐµÑÑ ÑÐ°Ð· ÑÐµÑÐµÐ· Ð¼Ð¸Ð½ÑÑÑ "
                                  "Ð¸Ð»Ð¸ Ð½Ð°Ð¿Ð¸ÑÐ¸ÑÐµ Ð² /support.")
    # Ð¢ÑÐ¸Ð°Ð»ÑÐ½Ð°Ñ Ð²Ð¾ÑÐ¾Ð½ÐºÐ°: ÑÑÐ°Ð·Ñ Ð¿Ð¾ÐºÐ°Ð·ÑÐ²Ð°ÐµÐ¼ ÑÐ°ÑÐ¸ÑÑ. Ð Ð°Ð½ÑÑÐµ Ð¿Ð¾ÑÐ»Ðµ ÑÑÐ¸Ð°Ð»Ð° ÐºÐ½Ð¾Ð¿Ð¾Ðº
    # Ð¿Ð¾ÐºÑÐ¿ÐºÐ¸ Ð½Ðµ Ð±ÑÐ»Ð¾ Ð²Ð¾Ð¾Ð±ÑÐµ â ÑÐ°Ð³ Ðº Ð¾Ð¿Ð»Ð°ÑÐµ ÑÐµÑÑÐ»ÑÑ, Ð¾ÑÑÑÐ´Ð° 0 Ð¾Ð¿Ð»Ð°Ñ.
    plan_kb = []
    for k, (stars, days, name) in PLANS.items():
        plan_kb.append([InlineKeyboardButton(text=f"{name} â {stars} â­", callback_data=f"pay:{k}")])
    plan_kb.append([
        InlineKeyboardButton(text="ð ÐÑÐºÑÑÑÑ Ð² ÐºÐ»Ð¸ÐµÐ½ÑÐµ", url=f"https://{SUB_HOST}/open-client?uid={u['uuid']}&url={sub_url(u['uuid'])}"),
        InlineKeyboardButton(text="â¡ ÐÑÐ¾Ð²ÐµÑÐ¸ÑÑ ÑÐºÐ¾ÑÐ¾ÑÑÑ", callback_data="speed"),
    ])
    plan_kb.append([
        InlineKeyboardButton(text="ð ÐÐ½ÑÑÑÑÐºÑÐ¸Ñ (Ð±ÐµÐ· Telegram)", url=f"https://{SUB_HOST}/?uid={u['uuid']}"),
        InlineKeyboardButton(text="ð ÐÐ¾Ð´Ð´ÐµÑÐ¶ÐºÐ°", callback_data="support"),
    ])
    await call.message.answer(
        "<b>ÐÐ¾ÑÐ¾Ð²Ð¾ â Ð´Ð¾ÑÑÑÐ¿ Ð°ÐºÑÐ¸Ð²Ð¸ÑÐ¾Ð²Ð°Ð½</b>\n"
        "ÐÐ¾Ð´Ð¿Ð¸ÑÐºÐ°:\n<code>" + sub_url(u["uuid"]) + "</code>\n\n"
        f"ÐÑÐ¾Ð±Ð½ÑÐ¹ Ð¿ÐµÑÐ¸Ð¾Ð´: {TRIAL_HOURS} Ñ ({TRIAL_GB} ÐÐ).\n\n"
        "<b>Android</b> â Happ Ð¸Ð»Ð¸ v2rayNG: Â«ÐÐ¾Ð´Ð¿Ð¸ÑÐºÐ¸Â» â Â«+Â» â Ð²ÑÑÐ°Ð²Ð¸ÑÑ ÑÑÑÐ»ÐºÑ\n"
        "<b>iOS</b> â Streisand: Ð´Ð¾Ð±Ð°Ð²Ð¸ÑÑ Ð¿Ð¾Ð´Ð¿Ð¸ÑÐºÑ\n"
        "<b>Windows/Mac</b> â NekoBox / ClashMeta: Â«ÐÐ¾Ð´Ð¿Ð¸ÑÐºÐ¸Â»\n\n"
        "Ð¢ÑÐ¸Ð°Ð» Ð·Ð°ÐºÐ¾Ð½ÑÐ¸ÑÑÑ â Ð´Ð¾ÑÑÑÐ¿ Ð¿ÑÐ¾Ð¿Ð°Ð´ÑÑ. ÐÑÐ¾Ð´Ð»Ð¸ÑÑ Ð¼Ð¾Ð¶Ð½Ð¾ Ð¿ÑÑÐ¼Ð¾ Ð·Ð´ÐµÑÑ:",
        parse_mode=ParseMode.HTML,
        reply_markup=InlineKeyboardMarkup(inline_keyboard=plan_kb))

@router.callback_query(F.data == "speed")
async def cb_speed(call):
    await call.answer("ÐÐ°Ð¼ÐµÑÑÑâ¦")
    rows = await rank_nodes()
    lines = []
    for i, r in enumerate(rows, 1):
        mark = "ð" if i == 1 else " "
        val = f"{r['ms']} Ð¼Ñ" if r["ms"] is not None else "Ð½ÐµÑ Ð¾ÑÐ²ÐµÑÐ°"
        lines.append(f"{mark} {i}. <b>{html.escape(r['name'])}</b> â {val}")
    best = rows[0]["name"] if rows else ""
    u = get_user(call.from_user.id)
    await call.message.answer(
        "Ð¡ÐºÐ¾ÑÐ¾ÑÑÑ Ð´Ð¾ ÑÐµÑÐ²ÐµÑÐ¾Ð²:\n" + "\n".join(lines) +
        f"\n\nÐÑÑÑÑÐµÐµ Ð¾ÑÐ²ÐµÑÐ°ÐµÑ <b>{html.escape(best)}</b> â Ð¾Ð½ ÑÐ¶Ðµ Ð¿ÐµÑÐ²ÑÐ¹ Ð² Ð²Ð°ÑÐµÐ¹ Ð¿Ð¾Ð´Ð¿Ð¸ÑÐºÐµ."
        f"\n\nÐÑÐºÑÑÑÑ Ð¿Ð¾Ð´ÑÐ¾Ð±Ð½Ð¾ÑÑÐ¸: https://{SUB_HOST}/?uid={u['uuid']}",
        parse_mode=ParseMode.HTML)

@router.callback_query(F.data.startswith("pay:"))
async def cb_pay(call, bot: Bot):
    plan = call.data.split(":", 1)[1]
    if plan not in PLANS: return
    stars, days, name = PLANS[plan]
    uid = call.from_user.id
    now = int(time.time())
    # ÐÐ°ÑÐ¸ÑÐ° Ð¾Ñ Ð´Ð²Ð¾Ð¹Ð½Ð¾Ð¹ Ð¾Ð¿Ð»Ð°ÑÑ: ÐµÑÐ»Ð¸ Ð¿Ð¾ ÑÑÐ¾Ð¼Ñ ÑÐ°ÑÐ¸ÑÑ ÑÐ¶Ðµ Ð¿Ð»Ð°ÑÐ¸Ð»Ð¸ Ð² Ð¿Ð¾ÑÐ»ÐµÐ´Ð½Ð¸Ðµ 30 Ð¼Ð¸Ð½ÑÑ â
    # Ð½Ðµ Ð²ÑÑÑÐ°Ð²Ð»ÑÐµÐ¼ Ð½Ð¾Ð²ÑÐ¹ ÑÑÑÑ, Ð° Ð¿Ð¾ÐºÐ°Ð·ÑÐ²Ð°ÐµÐ¼ ÑÐ¶Ðµ Ð´ÐµÐ¹ÑÑÐ²ÑÑÑÐ¸Ð¹ Ð´Ð¾ÑÑÑÐ¿.
    with db() as c:
        recent = c.execute(
            "SELECT ts FROM payments WHERE uid=? AND plan=? AND status='paid' AND ts>?",
            (uid, plan, now - 1800)).fetchone()
        pending = c.execute(
            "SELECT ts FROM invoices WHERE uid=? AND plan=? AND status='sent' AND ts>?",
            (uid, plan, now - 600)).fetchone()
    if recent:
        u = get_user(uid)
        await call.answer("Ð£Ð¶Ðµ Ð¾Ð¿Ð»Ð°ÑÐµÐ½Ð¾", show_alert=True)
        await call.message.answer(
            "Ð­ÑÐ¾Ñ ÑÐ°ÑÐ¸Ñ ÑÐ¶Ðµ Ð¾Ð¿Ð»Ð°ÑÐµÐ½ â Ð²ÑÐ¾ÑÐ¾Ð¹ ÑÑÑÑ Ð²ÑÑÑÐ°Ð²Ð»ÑÑÑ Ð½Ðµ Ð±ÑÐ´Ñ, ÑÑÐ¾Ð±Ñ Ð½Ðµ Ð±ÑÐ»Ð¾ Ð´Ð²Ð¾Ð¹Ð½Ð¾Ð³Ð¾ ÑÐ¿Ð¸ÑÐ°Ð½Ð¸Ñ.\n\n"
            "ÐÐ¾Ð´Ð¿Ð¸ÑÐºÐ°:\n<code>{}</code>".format(sub_url(u["uuid"])),
            parse_mode=ParseMode.HTML)
        return
    if pending:
        await call.answer("Ð¡ÑÑÑ ÑÐ¶Ðµ Ð²ÑÑÑÐ°Ð²Ð»ÐµÐ½", show_alert=True)
        await call.message.answer(
            "Ð¡ÑÑÑ Ð½Ð° ÑÑÐ¾Ñ ÑÐ°ÑÐ¸Ñ ÑÐ¶Ðµ Ð²ÑÑÑÐ°Ð²Ð»ÐµÐ½ Ð¸ Ð¶Ð´ÑÑ Ð¾Ð¿Ð»Ð°ÑÑ. ÐÑÐ¾Ð²ÐµÑÑÑÐµ ÑÐ¾Ð¾Ð±ÑÐµÐ½Ð¸Ñ Ñ Ð¾Ð¿Ð»Ð°ÑÐ¾Ð¹ â "
            "Ð¿Ð¾Ð²ÑÐ¾ÑÐ½ÑÐ¹ ÑÑÑÑ ÑÐ¾Ð·Ð´Ð°Ð²Ð°ÑÑ Ð½Ðµ Ð±ÑÐ´Ñ, ÑÑÐ¾Ð±Ñ Ð½Ðµ Ð±ÑÐ»Ð¾ Ð´Ð²Ð¾Ð¹Ð½Ð¾Ð³Ð¾ ÑÐ¿Ð¸ÑÐ°Ð½Ð¸Ñ.")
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
    # Ð¸Ð´ÐµÐ¼Ð¿Ð¾ÑÐµÐ½ÑÐ½Ð¾ÑÑÑ: Ð¿Ð¾Ð²ÑÐ¾ÑÐ½ÑÐ¹ successful_payment Ð½Ðµ Ð´Ð¾Ð»Ð¶ÐµÐ½ Ð½Ð°ÑÐ¸ÑÐ»ÑÑÑ Ð´Ð½Ð¸ Ð´Ð²Ð°Ð¶Ð´Ñ
    with db() as c:
        row = c.execute("SELECT id FROM payments WHERE charge_id=? AND status='paid'", (charge,)).fetchone()
    if row:
        u0 = get_user(uid)
        log.info("payment %s already recorded, skip grant", charge)
        until0 = grant_days(uid, 0)
        await message.answer(
            "ÐÐ¿Ð»Ð°ÑÐ° ÑÐ¶Ðµ Ð·Ð°ÑÐ¸ÑÐ»ÐµÐ½Ð°. ÐÐ¾ÑÑÑÐ¿ Ð´Ð¾ <b>%s</b>.\n\nÐÐ¾Ð´Ð¿Ð¸ÑÐºÐ°:\n<code>%s</code>"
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
            # Ð±Ð¾Ð½ÑÑ Ð¿ÑÐ¸Ð³Ð»Ð°ÑÐ¸Ð²ÑÐµÐ¼Ñ: 3 Ð¿ÑÐ¸Ð³Ð»Ð°ÑÑÐ½Ð½ÑÑ = +7 Ð´Ð½ÐµÐ¹
            with db() as c:
                row = c.execute("SELECT invited FROM users WHERE uid=?", (inv,)).fetchone()
            if row and row["invited"] % 3 == 0:
                grant_days(inv, 7)
                await bot.send_message(inv, "ÐÐ¾Ð½ÑÑ: 3 Ð¿ÑÐ¸Ð³Ð»Ð°ÑÑÐ½Ð½ÑÑ â +7 Ð´Ð½ÐµÐ¹ Ð´Ð¾ÑÑÑÐ¿Ð° ð")
        except Exception as e:
            log.warning("ref bonus failed: %s", e)
    await message.answer(
        f"ÐÐ¿Ð»Ð°ÑÐµÐ½Ð¾! ÐÐ¾ÑÑÑÐ¿ Ð´Ð¾ <b>{time.strftime('%d.%m.%Y', time.localtime(until))}</b>.\n\n"
        f"ÐÐ¾Ð´Ð¿Ð¸ÑÐºÐ°:\n<code>{sub_url(u['uuid'])}</code>",
        parse_mode=ParseMode.HTML)

@router.message(Command("paylist"))
async def cmd_paylist(message):
    """ÐÐ´Ð¼Ð¸Ð½: Ð·Ð°ÐºÐ°Ð·Ñ Ð² ÑÑÐ±Ð»ÑÑ â ÑÐ²ÐµÐ¶Ð¸Ðµ ÑÐ²ÐµÑÑÑ."""
    if message.from_user.id != ADMIN_ID:
        await message.answer("ÐÐµÐ´Ð¾ÑÑÐ°ÑÐ¾ÑÐ½Ð¾ Ð¿ÑÐ°Ð²."); return
    with db() as c:
        rows = c.execute(
            "SELECT id, uid, plan, amount, days, status, created FROM pay_orders "
            "ORDER BY created DESC LIMIT 20").fetchall()
    if not rows:
        await message.answer("ÐÐ°ÐºÐ°Ð·Ð¾Ð² Ð¿Ð¾ÐºÐ° Ð½ÐµÑ."); return
    lines = ["<b>ÐÐ°ÐºÐ°Ð·Ñ Ð² ÑÑÐ±Ð»ÑÑ</b>"]
    for r in rows:
        st = {"created": "Ð¾Ð¶Ð¸Ð´Ð°ÐµÑ Ð¾Ð¿Ð»Ð°ÑÑ", "pending": "Ð¾Ð¶Ð¸Ð´Ð°ÐµÑ Ð¾Ð¿Ð»Ð°ÑÑ",
              "paid": "Ð¾Ð¿Ð»Ð°ÑÐµÐ½"}.get(r["status"], r["status"])
        lines.append("â¢ %s Â· %s â½ Â· %s Ð´Ð½ Â· <code>%s</code> Â· %s" % (
            r["id"], r["amount"], r["days"], r["uid"], st))
    lines.append("\nÐÐ¾Ð´ÑÐ²ÐµÑÐ´Ð¸ÑÑ: <code>/payok ord_x</code>")
    await message.answer("\n".join(lines), parse_mode=ParseMode.HTML)


@router.message(Command("payok"))
async def cmd_payok(message):
    """ÐÐ´Ð¼Ð¸Ð½: Ð¿Ð¾Ð´ÑÐ²ÐµÑÐ´Ð¸ÑÑ Ð¾Ð¿Ð»Ð°ÑÑ ÑÑÐ±Ð»ÑÐ¼Ð¸ Ð²ÑÑÑÐ½ÑÑ Ð¸ Ð²ÑÐ´Ð°ÑÑ Ð´Ð¾ÑÑÑÐ¿."""
    if message.from_user.id != ADMIN_ID:
        await message.answer("ÐÐµÐ´Ð¾ÑÑÐ°ÑÐ¾ÑÐ½Ð¾ Ð¿ÑÐ°Ð²."); return
    parts = (message.text or "").split()
    if len(parts) < 2:
        await message.answer("Ð¤Ð¾ÑÐ¼Ð°Ñ: /payok <order_id>"); return
    oid = parts[1].strip()
    with db() as c:
        ok, msg, row = ruble_pay.confirm_order(c, oid, "manual")
        if not ok:
            await message.answer("ÐÐ°ÐºÐ°Ð· Ð½Ðµ Ð½Ð°Ð¹Ð´ÐµÐ½."); return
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
                "â <b>ÐÐ¿Ð»Ð°ÑÐ° Ð¿Ð¾Ð»ÑÑÐµÐ½Ð°</b>\n\nÐ¢Ð°ÑÐ¸Ñ: %s Ð´Ð½ÐµÐ¹. ÐÐ¾ÑÑÑÐ¿ Ð´Ð¾: %s\n\n"
                "ÐÐ¾Ð´Ð¿Ð¸ÑÐºÐ° Ð¸ ÐºÐ¾Ð½ÑÐ¸Ð³Ð¸:\n<code>%s</code>" % (
                    days, time.strftime("%d.%m.%Y", time.localtime(until)), sub_url(get_user(uid)["uuid"])),
                parse_mode=ParseMode.HTML)
        except Exception as e:
            log.warning("payok notify failed uid=%s: %s", uid, e)
    await message.answer("ÐÐ¿Ð»Ð°ÑÐ° Ð¿Ð¾Ð´ÑÐ²ÐµÑÐ¶Ð´ÐµÐ½Ð°, Ð´Ð¾ÑÑÑÐ¿ Ð²ÑÐ´Ð°Ð½.")


@router.message(Command("promogen"))
async def cmd_promogen(message):
    """ÐÐ´Ð¼Ð¸Ð½: ÑÐ³ÐµÐ½ÐµÑÐ¸ÑÐ¾Ð²Ð°ÑÑ Ð¿ÑÐ¾Ð¼Ð¾ÐºÐ¾Ð´Ñ. /promogen <ÑÐ¸Ð¿> <ÐºÐ¾Ð»Ð¸ÑÐµÑÑÐ²Ð¾> [ÑÑÐ¾Ðº_Ð¶Ð¸Ð·Ð½Ð¸_Ñ]"""
    if message.from_user.id != ADMIN_ID:
        await message.answer("ÐÐµÐ´Ð¾ÑÑÐ°ÑÐ¾ÑÐ½Ð¾ Ð¿ÑÐ°Ð²."); return
    parts = (message.text or "").split()
    ptype = parts[1] if len(parts) > 1 else "d7"
    if ptype not in promo_codes.PROMO_TYPES:
        await message.answer("Ð¢Ð¸Ð¿Ñ: " + ", ".join(promo_codes.PROMO_TYPES.keys())); return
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
        "<b>ÐÑÐ¾Ð¼Ð¾ÐºÐ¾Ð´Ñ Ð³Ð¾ÑÐ¾Ð²Ñ</b>\n\n" + "\n".join(made) +
        f"\n\nÐ¢Ð¸Ð¿: {label}. ÐÑÐ¸Ð¼ÐµÐ½ÐµÐ½Ð¸Ð¹ Ð½Ð° ÐºÐ¾Ð´: {total}." +
        (f" Ð¡ÑÐ¾Ðº Ð¶Ð¸Ð·Ð½Ð¸ ÐºÐ¾Ð´Ð°: {ttl} Ñ." if ttl else " ÐÐ¾Ð´ Ð±ÐµÑÑÑÐ¾ÑÐ½ÑÐ¹."),
        parse_mode=ParseMode.HTML)


@router.message(Command("promolist"))
async def cmd_promolist(message):
    """ÐÐ´Ð¼Ð¸Ð½: ÑÐ²Ð¾Ð´ÐºÐ° Ð¿Ð¾ Ð¿ÑÐ¾Ð¼Ð¾ÐºÐ¾Ð´Ð°Ð¼ â ÑÐºÐ¾Ð»ÑÐºÐ¾ Ð²ÑÐ´Ð°Ð½Ð¾, Ð°ÐºÑÐ¸Ð²Ð¸ÑÐ¾Ð²Ð°Ð½Ð¾."""
    if message.from_user.id != ADMIN_ID:
        await message.answer("ÐÐµÐ´Ð¾ÑÑÐ°ÑÐ¾ÑÐ½Ð¾ Ð¿ÑÐ°Ð²."); return
    with db() as c:
        rows = c.execute(
            "SELECT ptype, COUNT(*) n, SUM(used) u, SUM(total) t FROM promo_codes "
            "GROUP BY ptype").fetchall()
        total_codes = c.execute("SELECT COUNT(*) n FROM promo_codes").fetchone()["n"]
        red = c.execute("SELECT COUNT(*) n FROM promo_used").fetchone()["n"]
    lines = ["<b>ÐÑÐ¾Ð¼Ð¾ÐºÐ¾Ð´Ñ</b>", f"ÐÑÐµÐ³Ð¾ ÐºÐ¾Ð´Ð¾Ð²: {total_codes}. ÐÐºÑÐ¸Ð²Ð°ÑÐ¸Ð¹: {red}.", ""]
    for r in rows:
        label = promo_codes.PROMO_TYPES.get(r["ptype"], (0, 0, r["ptype"]))[2]
        lines.append("â¢ %s â ÐºÐ¾Ð´Ð¾Ð² %d, Ð¸ÑÐ¿Ð¾Ð»ÑÐ·Ð¾Ð²Ð°Ð½Ð¾ %s Ð¸Ð· %s" % (label, r["n"], r["u"] or 0, r["t"] or 0))
    await message.answer("\n".join(lines), parse_mode=ParseMode.HTML)


@router.message(Command("plan"))
async def cmd_plan(message):
    """ÐÐ´Ð¼Ð¸Ð½: Ð¿Ð»Ð°Ð½ Ð²Ð½ÐµÑÐ½ÐµÐ³Ð¾ ÑÑÐ°ÑÐ¸ÐºÐ° â Ð¿Ð»Ð¾ÑÐ°Ð´ÐºÐ¸ Ð¸ Ð³Ð¾ÑÐ¾Ð²ÑÐµ ÑÐµÐºÑÑÑ."""
    if message.from_user.id != ADMIN_ID:
        await message.answer("ÐÐµÐ´Ð¾ÑÑÐ°ÑÐ¾ÑÐ½Ð¾ Ð¿ÑÐ°Ð²."); return
    lines = ["<b>ÐÐ»Ð¾ÑÐ°Ð´ÐºÐ¸ Ð²Ð½ÐµÑÐ½ÐµÐ³Ð¾ ÑÑÐ°ÑÐ¸ÐºÐ°</b>"]
    for p in external.PLATFORMS:
        lines.append("â¢ %s (tier %d) â %s" % (p["name"], p["tier"], ", ".join(p["topics"][:3])))
    lines.append("\n<b>Ð¨Ð°Ð±Ð»Ð¾Ð½Ñ ÑÐºÑÐ¿ÐµÑÑÐ½ÑÑ Ð¾ÑÐ²ÐµÑÐ¾Ð²</b>")
    for t in external.ANSWER_TEMPLATES:
        lines.append("â¢ %s â %s" % (t["id"], ", ".join(t["match"][:3])))
    lines.append("\n<b>ÐÐ¾ÑÐ¾Ð²ÑÐµ Ð¿Ð¾ÑÑÑ</b>")
    for t in external.POST_TEMPLATES:
        lines.append("â¢ %s" % t["id"])
    lines.append("\nÐÑÐµ ÑÐµÐºÑÑÑ Ð¿ÑÐ¾ÑÐ¾Ð´ÑÑ ÑÑÐ¾Ð¿-Ð»Ð¸ÑÑ: /plan_text <id>")
    await message.answer("\n".join(lines), parse_mode=ParseMode.HTML)


@router.message(Command("plan_text"))
async def cmd_plan_text(message):
    """ÐÐ´Ð¼Ð¸Ð½: Ð²ÑÐ´Ð°ÑÑ ÑÐµÐºÑÑ Ð²Ð½ÐµÑÐ½ÐµÐ³Ð¾ Ð¿Ð¾ÑÑÐ° Ð¸Ð»Ð¸ ÑÐ°Ð±Ð»Ð¾Ð½Ð° Ð¾ÑÐ²ÐµÑÐ°."""
    if message.from_user.id != ADMIN_ID:
        await message.answer("ÐÐµÐ´Ð¾ÑÑÐ°ÑÐ¾ÑÐ½Ð¾ Ð¿ÑÐ°Ð²."); return
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) < 2:
        await message.answer("Ð¤Ð¾ÑÐ¼Ð°Ñ: /plan_text <id>"); return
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
        await message.answer("ÐÐµ Ð½Ð°Ð¹Ð´ÐµÐ½Ð¾. Ð¡Ð¿Ð¸ÑÐ¾Ðº: /plan"); return
    ok, reason = safe_text(text)
    if not ok:
        await message.answer("ÐÐ°Ð±Ð»Ð¾ÐºÐ¸ÑÐ¾Ð²Ð°Ð½Ð¾ ÑÑÐ¾Ð¿-Ð»Ð¸ÑÑÐ¾Ð¼: %s" % reason); return
    await message.answer(text, parse_mode=ParseMode.HTML, disable_web_page_preview=True)


@router.message(Command("match"))
async def cmd_match(message):
    """ÐÐ¾Ð´Ð¾Ð±ÑÐ°ÑÑ ÑÐ°Ð±Ð»Ð¾Ð½ ÑÐºÑÐ¿ÐµÑÑÐ½Ð¾Ð³Ð¾ Ð¾ÑÐ²ÐµÑÐ° Ð¿Ð¾Ð´ ÑÐµÐºÑÑ Ð²Ð¾Ð¿ÑÐ¾ÑÐ°."""
    if message.from_user.id != ADMIN_ID:
        await message.answer("ÐÐµÐ´Ð¾ÑÑÐ°ÑÐ¾ÑÐ½Ð¾ Ð¿ÑÐ°Ð²."); return
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) < 2:
        await message.answer("Ð¤Ð¾ÑÐ¼Ð°Ñ: /match <ÑÐµÐºÑÑ Ð²Ð¾Ð¿ÑÐ¾ÑÐ°>"); return
    t = external.match_template(parts[1])
    if not t:
        await message.answer("ÐÐ¾Ð´ÑÐ¾Ð´ÑÑÐµÐ³Ð¾ ÑÐ°Ð±Ð»Ð¾Ð½Ð° Ð½ÐµÑ â Ð¾ÑÐ²ÐµÑÐ°ÐµÐ¼ Ð¿Ð¾ ÑÑÑÐµÑÑÐ²Ñ Ð±ÐµÐ· ÑÐ°Ð±Ð»Ð¾Ð½Ð°."); return
    ok, reason = safe_text(t["text"])
    if not ok:
        await message.answer("ÐÐ°Ð±Ð»Ð¾ÐºÐ¸ÑÐ¾Ð²Ð°Ð½Ð¾ ÑÑÐ¾Ð¿-Ð»Ð¸ÑÑÐ¾Ð¼: %s" % reason); return
    await message.answer(t["text"], parse_mode=ParseMode.HTML, disable_web_page_preview=True)


@router.message(Command("post"))
async def cmd_post(message):
    """ÐÐ´Ð¼Ð¸Ð½: Ð¾Ð¿ÑÐ±Ð»Ð¸ÐºÐ¾Ð²Ð°ÑÑ ÑÐµÐºÑÑ Ð² ÐºÐ°Ð½Ð°Ð» ÑÐµÑÐ²Ð¸ÑÐ°. /post <ÑÐµÐºÑÑ>"""
    if message.from_user.id != ADMIN_ID:
        await message.answer("ÐÐµÐ´Ð¾ÑÑÐ°ÑÐ¾ÑÐ½Ð¾ Ð¿ÑÐ°Ð²."); return
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) < 2:
        await message.answer("Ð¤Ð¾ÑÐ¼Ð°Ñ: /post <ÑÐµÐºÑÑ>"); return
    ok, reason = safe_text(parts[1])
    if not ok:
        await message.answer(f"ÐÑÐ±Ð»Ð¸ÐºÐ°ÑÐ¸Ñ Ð·Ð°Ð±Ð»Ð¾ÐºÐ¸ÑÐ¾Ð²Ð°Ð½Ð°: {reason}.\n"
                             "Ð¡ÑÐ¾ÑÐ¼ÑÐ»Ð¸ÑÑÐ¹ÑÐµ ÑÐµÐºÑÑ Ð±ÐµÐ· Ð·Ð°Ð¿ÑÐµÑÑÐ½Ð½ÑÑ Ð¾Ð±ÐµÑÐ°Ð½Ð¸Ð¹.")
        return
    try:
        await bot.send_message(int(CHANNEL_ID), parts[1], parse_mode=ParseMode.HTML,
                               disable_web_page_preview=True)
        await message.answer("ÐÐ¿ÑÐ±Ð»Ð¸ÐºÐ¾Ð²Ð°Ð½Ð¾ Ð² ÐºÐ°Ð½Ð°Ð»Ðµ.")
    except Exception as e:
        await message.answer(f"ÐÐµ ÑÐ´Ð°Ð»Ð¾ÑÑ Ð¾Ð¿ÑÐ±Ð»Ð¸ÐºÐ¾Ð²Ð°ÑÑ: {e}")

@router.message(Command("support"))
async def cmd_support(message):
    await message.answer(f"ÐÐ¾Ð´Ð´ÐµÑÐ¶ÐºÐ°: @{SUPPORT_USER}" if SUPPORT_USER else "ÐÐ¾Ð´Ð´ÐµÑÐ¶ÐºÐ°: Ð½Ð°Ð¿Ð¸ÑÐ¸ÑÐµ Ð² ÑÑÐ¾Ñ ÑÐ°Ñ.")

@router.message(Command("faq"))
async def cmd_faq(message):
    await message.answer(
        "<b>Ð§Ð°ÑÑÑÐµ Ð²Ð¾Ð¿ÑÐ¾ÑÑ</b>\n\n"
        "<b>ÐÐµ Ð¿Ð¾Ð´ÐºÐ»ÑÑÐ°ÐµÑÑÑ</b>\n"
        "1) ÐÑÐ¾Ð²ÐµÑÑÑÐµ, ÑÑÐ¾ Ð² ÐºÐ»Ð¸ÐµÐ½ÑÐµ Ð²ÑÐ±ÑÐ°Ð½Ð° Ð¿Ð¾Ð´Ð¿Ð¸ÑÐºÐ°, Ð° Ð½Ðµ ÑÑÐ°ÑÑÐ¹ ÐºÐ¾Ð½ÑÐ¸Ð³.\n"
        "2) ÐÐµÑÐµÐºÐ»ÑÑÐ¸ÑÐµÑÑ Ð½Ð° Ð´ÑÑÐ³ÑÑ Ð½Ð¾Ð´Ñ Ð¸Ð· ÑÐ¿Ð¸ÑÐºÐ°.\n"
        "3) ÐÐ±Ð½Ð¾Ð²Ð¸ÑÐµ ÐºÐ»Ð¸ÐµÐ½Ñ Ð´Ð¾ Ð¿Ð¾ÑÐ»ÐµÐ´Ð½ÐµÐ¹ Ð²ÐµÑÑÐ¸Ð¸.\n"
        "4) ÐÐ°Ð¿Ð¸ÑÐ¸ÑÐµ Ð² /support â Ð¿ÑÐ¸ÑÐ»ÑÐ¼ ÑÐ°Ð±Ð¾ÑÑÑ Ð½Ð¾Ð´Ñ.\n\n"
        "<b>Ð¡ÐºÐ¾Ð»ÑÐºÐ¾ ÑÑÐ°ÑÐ¸ÐºÐ°</b>\n"
        "Ð¢Ð°ÑÐ¸ÑÑ Ð±ÐµÐ·Ð»Ð¸Ð¼Ð¸ÑÐ½ÑÐµ Ð² ÑÐ°Ð¼ÐºÐ°Ñ ÑÐµÑÑÐ½Ð¾Ð³Ð¾ Ð¸ÑÐ¿Ð¾Ð»ÑÐ·Ð¾Ð²Ð°Ð½Ð¸Ñ; ÑÐ¾ÑÑÐµÐ½ÑÑ Ð¸ P2P "
        "Ð·Ð°Ð¿ÑÐµÑÐµÐ½Ñ ÑÑÐ»Ð¾Ð²Ð¸ÑÐ¼Ð¸ ÑÐµÑÐ²Ð¸ÑÐ°.\n\n"
        "<b>ÐÐ¾Ð·Ð²ÑÐ°Ñ</b>\n"
        "Ð ÑÐµÑÐµÐ½Ð¸Ðµ 7 Ð´Ð½ÐµÐ¹ Ñ Ð¿ÐµÑÐ²Ð¾Ð¹ Ð¾Ð¿Ð»Ð°ÑÑ Ð²Ð¾Ð·Ð²ÑÐ°ÑÐ°ÐµÐ¼ Stars Ð¿Ð¾Ð»Ð½Ð¾ÑÑÑÑ.",
        parse_mode=ParseMode.HTML)

@router.message(Command("app"))
async def cmd_app(message, bot: Bot):
    """ÐÑÐºÑÑÑÑ Mini App Ñ ÑÐ°ÑÐ¸ÑÐ°Ð¼Ð¸."""
    await message.answer(
        "Ð¢Ð°ÑÐ¸ÑÑ Ð¸ Ð¾Ð¿Ð»Ð°ÑÐ° â Ð² Ð¿ÑÐ¸Ð»Ð¾Ð¶ÐµÐ½Ð¸Ð¸:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="ð³ Ð¢Ð°ÑÐ¸ÑÑ", web_app=WebAppInfo(url=f"https://{SUB_HOST}/app"))],
        ]))


@router.message(Command("lead"))
async def cmd_lead(message):
    """ÐÑÐ´Ð°ÑÑ Ð¿Ð¾Ð»ÐµÐ·Ð½ÑÑ Ð¿Ð°Ð¼ÑÑÐºÑ. ÐÐ°Ð¶Ð´Ð°Ñ Ð¿Ð°Ð¼ÑÑÐºÐ° Ð¿Ð¾Ð¼ÐµÑÐµÐ½Ð° ÑÐ²Ð¾Ð¸Ð¼ ÐºÐ¾Ð´Ð¾Ð¼ Ð¸ÑÑÐ¾ÑÐ½Ð¸ÐºÐ°."""
    args = (message.text or "").split(maxsplit=1)
    key = args[1].strip() if len(args) > 1 else ""
    if key not in LEAD_MAGNETS:
        await message.answer(
            "ÐÐ¾ÑÑÑÐ¿Ð½ÑÐµ Ð¿Ð°Ð¼ÑÑÐºÐ¸: " + ", ".join(LEAD_MAGNETS.keys()) + "\n"
            "Ð¤Ð¾ÑÐ¼Ð°Ñ: /lead <ÐºÐ¾Ð´>", parse_mode=ParseMode.HTML)
        return
    text = lead_text(key)
    if not text:
        await message.answer("ÐÐ°Ð¼ÑÑÐºÐ° Ð²ÑÐµÐ¼ÐµÐ½Ð½Ð¾ Ð½ÐµÐ´Ð¾ÑÑÑÐ¿Ð½Ð°.")
        return
    src = LEAD_SRC.get(key, "src_lead")
    botname = os.getenv("BOT_USERNAME", "vpn_bot")
    await message.answer(text + "\n\nÐ¡ÑÑÐ»ÐºÐ° Ð´Ð»Ñ Ð¿ÐµÑÐµÑÐ¾Ð´Ð°: https://t.me/%s?start=%s" % (botname, src),
                         parse_mode=ParseMode.HTML)


@router.message(Command("ref"))
async def cmd_ref(message):
    u = get_user(message.from_user.id)
    link = f"https://t.me/{os.getenv('BOT_USERNAME','vpn_bot')}?start=ref_{message.from_user.id}"
    invited = u.get("invited", 0) or 0
    earned = (invited // 3) * 7
    pending = 3 - (invited % 3)
    await message.answer(
        f"ÐÐ°ÑÐ° ÑÑÑÐ»ÐºÐ° Ð´Ð»Ñ Ð´ÑÑÐ·ÐµÐ¹:\n<code>{link}</code>\n\n"
        f"ÐÑÐ¸Ð³Ð»Ð°ÑÐµÐ½Ð¾: {invited}. ÐÐ°ÑÐ¸ÑÐ»ÐµÐ½Ð¾ Ð±Ð¾Ð½ÑÑÐ¾Ð¼: {earned} Ð´Ð½ÐµÐ¹. "
        f"ÐÐ¾ ÑÐ»ÐµÐ´ÑÑÑÐµÐ³Ð¾ Ð±Ð¾Ð½ÑÑÐ°: {pending} Ð¿ÑÐ¸Ð³Ð»Ð°ÑÑÐ½Ð½ÑÑ.\n\n"
        f"ÐÑÑÐ³ ÑÐ¾Ð¶Ðµ Ð¿Ð¾Ð»ÑÑÐ°ÐµÑ +1 Ð´ÐµÐ½Ñ Ð¿ÑÐ¸ Ð¿ÐµÑÐµÑÐ¾Ð´Ðµ Ð¿Ð¾ ÑÑÑÐ»ÐºÐµ.",
        parse_mode=ParseMode.HTML)

@router.message(Command("mira"))
async def cmd_mira(message):
    """ÐÐ°ÑÑÐ½ÑÑÐºÐ° Mira: ÑÑÑÐ»ÐºÐ° + Ð±Ð¾Ð½ÑÑÐ½ÑÐµ Ð´Ð½Ð¸ VPN Ð·Ð° Ð¿ÐµÑÐµÑÐ¾Ð´."""
    text = mira_ref.MIRA_TEXT.format(link=mira_ref.mira_link(),
                                      days=mira_ref.MIRA_BONUS_DAYS,
                                      invitee=mira_ref.MIRA_INVITEE_DAYS,
                                      invite=mira_ref.personal_link(message.from_user.id))
    ok, _ = safe_text(text)
    if not ok:
        text = ("<b>Mira â ÐÐ-Ð°ÑÑÐ¸ÑÑÐµÐ½Ñ Ð¿ÑÐ¾ÐµÐºÑÐ°</b>\n\n"
                "ÐÐ°ÑÐ° ÑÑÑÐ»ÐºÐ°: <code>%s</code>\n\n"
                "ÐÐ¾Ð½ÑÑ: %d Ð´Ð½Ñ Ð´Ð¾Ð¿Ð¾Ð»Ð½Ð¸ÑÐµÐ»ÑÐ½Ð¾Ð³Ð¾ Ð´Ð¾ÑÑÑÐ¿Ð° Ðº VPN Ð·Ð° Ð¿ÐµÑÐµÑÐ¾Ð´ Ð¿Ð¾ ÑÑÑÐ»ÐºÐµ."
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
    await message.answer(f"ÐÐ¾Ð»ÑÐ·Ð¾Ð²Ð°ÑÐµÐ»ÐµÐ¹: {users}\nÐÐºÑÐ¸Ð²Ð½ÑÑ: {active}\nÐ¢ÑÐ¸Ð°Ð»Ð¾Ð²: {trials}\n"
                         f"ÐÑÐ¾Ð´Ð°Ð¶: {paid['n']}\nÐÐ²ÑÐ·Ð´ ÑÐ¾Ð±ÑÐ°Ð½Ð¾: {paid['s'] or 0}")


@router.message(Command("refund"))
async def cmd_refund(message, bot: Bot):
    """ÐÐ°Ð¿ÑÐ¾Ñ Ð²Ð¾Ð·Ð²ÑÐ°ÑÐ° Stars: 7 Ð´Ð½ÐµÐ¹ Ñ Ð¿ÐµÑÐ²Ð¾Ð¹ Ð¾Ð¿Ð»Ð°ÑÑ. ÐÐ¾Ð·Ð²ÑÐ°Ñ = Ð¾ÑÐ·ÑÐ² Ð´Ð¾ÑÑÑÐ¿Ð°."""
    uid = message.from_user.id
    with db() as c:
        row = c.execute("""SELECT * FROM payments WHERE uid=? AND status='paid'
                            ORDER BY ts ASC LIMIT 1""", (uid,)).fetchone()
    if not row:
        await message.answer("ÐÐ¾ÐºÑÐ¿Ð¾Ðº Ð½Ðµ Ð½Ð°Ð¹Ð´ÐµÐ½Ð¾."); return
    pay = dict(row)
    if time.time() - pay["ts"] > 7 * 86400:
        await message.answer("ÐÑÐ¾ÑÐ»Ð¾ Ð±Ð¾Ð»ÑÑÐµ 7 Ð´Ð½ÐµÐ¹ Ñ Ð¿ÐµÑÐ²Ð¾Ð¹ Ð¾Ð¿Ð»Ð°ÑÑ â Ð²Ð¾Ð·Ð²ÑÐ°Ñ Ð¿Ð¾ Ð¿ÑÐ°Ð²Ð¸Ð»Ð°Ð¼ ÑÐµÑÐ²Ð¸ÑÐ° Ð½Ðµ Ð´Ð¾ÑÑÑÐ¿ÐµÐ½. "
                             "ÐÐ°Ð¿Ð¸ÑÐ¸ÑÐµ Ð² /support, ÑÐ°Ð·Ð±ÐµÑÑÐ¼ Ð²ÑÑÑÐ½ÑÑ."); return
    u = get_user(uid)
    try:
        await bot.refund_star_payment(user_id=uid, telegram_payment_charge_id=pay["charge_id"])
    except Exception as e:
        log.warning("refund failed uid=%s: %s", uid, e)
        await message.answer("ÐÐµ Ð¿Ð¾Ð»ÑÑÐ¸Ð»Ð¾ÑÑ Ð¾ÑÐ¾ÑÐ¼Ð¸ÑÑ Ð²Ð¾Ð·Ð²ÑÐ°Ñ Ð°Ð²ÑÐ¾Ð¼Ð°ÑÐ¸ÑÐµÑÐºÐ¸, Ð½Ð°Ð¿Ð¸ÑÐ¸ÑÐµ Ð² /support."); return
    with db() as c:
        c.execute("UPDATE payments SET status='refunded' WHERE id=?", (pay["id"],))
        c.execute("UPDATE users SET sub_until=0, refunded=1 WHERE uid=?", (uid,))
    await message.answer("ÐÐ¾Ð·Ð²ÑÐ°Ñ Ð¾ÑÐ¾ÑÐ¼Ð»ÐµÐ½, Stars Ð²ÐµÑÐ½ÑÑÑÑ Ð½Ð° Ð²Ð°Ñ Ð±Ð°Ð»Ð°Ð½Ñ Telegram. "
                         "ÐÐ¾ÑÑÑÐ¿ Ð¾ÑÐºÐ»ÑÑÑÐ½. Ð¡Ð¿Ð°ÑÐ¸Ð±Ð¾, ÑÑÐ¾ Ð±ÑÐ»Ð¸ Ñ Ð½Ð°Ð¼Ð¸ ð")

# ---------------- HTTP: Ð¾ÑÐ´Ð°ÑÐ° Ð¿Ð¾Ð´Ð¿Ð¸ÑÐºÐ¸ ----------------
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
    """Ð¢ÐµÐºÑÑÐ¸Ð¹ ÑÐ°ÑÐ¸Ñ: Ð¿Ð¾ÑÐ»ÐµÐ´Ð½ÑÑ Ð¾Ð¿Ð»Ð°ÑÐ°, Ð¸Ð½Ð°ÑÐµ Ð¿ÑÐ¾Ð±Ð½ÑÐ¹."""
    with db() as c:
        r = c.execute("SELECT plan FROM payments WHERE uid=? AND status='paid' ORDER BY id DESC LIMIT 1", (uid,)).fetchone()
        if r and r["plan"]:
            return str(r["plan"])
        r2 = c.execute("SELECT plan FROM invoices WHERE uid=? ORDER BY id DESC LIMIT 1", (uid,)).fetchone()
        if r2 and r2["plan"]:
            return str(r2["plan"])
    return "trial"

def routes_info():
    """Ð¡Ð¿Ð¸ÑÐ¾Ðº Ð¼Ð°ÑÑÑÑÑÐ¾Ð² Ð´Ð»Ñ ÐºÐ»Ð¸ÐµÐ½ÑÐ°: Ð¸Ð¼Ñ, ÑÐ¸Ð¿, Ð·Ð°Ð´ÐµÑÐ¶ÐºÐ°, Ð¿ÑÐ¸Ð·Ð½Ð°Ðº Ð¶Ð¸Ð²Ð¾ÑÑÐ¸.

    ÐÐ»Ð¸ÐµÐ½Ñ Ð¿Ð¾ÐºÐ°Ð·ÑÐ²Ð°ÐµÑ Ð¸Ñ Ð² ÑÑÑÐ½Ð¾Ð¼ Ð²ÑÐ±Ð¾ÑÐµ ÑÐµÑÐ²ÐµÑÐ°. ÐÐ¾ÑÑÐ´Ð¾Ðº ÑÐ¾Ð²Ð¿Ð°Ð´Ð°ÐµÑ Ñ
    ordered_nodes Ð±ÐµÐ· uid: ÑÐµÑÐ²ÐµÑ Ð¾ÑÐ´Ð°ÑÑ Ð²ÐµÑÑ Ð½Ð°Ð±Ð¾Ñ, Ð° ÐºÐ»Ð¸ÐµÐ½Ñ Ð²ÑÐ±Ð¸ÑÐ°ÐµÑ.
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

# ---------------- ÐÑÐ¸Ð²ÑÐ·ÐºÐ° ÑÑÑÑÐ¾Ð¹ÑÑÐ² (Ð´Ð»Ñ ÑÐ²Ð¾ÐµÐ³Ð¾ ÐºÐ»Ð¸ÐµÐ½ÑÐ°) ----------------
def device_token(uid):
    """ÐÐ¾Ð·Ð²ÑÐ°ÑÐ°ÐµÑ (ÑÐ¾Ð·Ð´Ð°ÑÑ) ÑÐ¾ÐºÐµÐ½ ÑÑÑÑÐ¾Ð¹ÑÑÐ²Ð° Ð¿Ð¾Ð»ÑÐ·Ð¾Ð²Ð°ÑÐµÐ»Ñ."""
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
    """ÐÑÑÑÐ¸Ð¹ Reality-Ð¼Ð°ÑÑÑÑÑ Ð¿Ð¾ Ð¶Ð¸Ð²Ð¾Ð¹ Ð·Ð°Ð´ÐµÑÐ¶ÐºÐµ."""
    nodes = [n for n in ordered_nodes(uid) if n.get("type") == "reality" and n.get("pbk")]
    health = ROUTE_HEALTH.get("rows") or {}
    nodes.sort(key=lambda n: (health.get(n.get("name"), {}).get("ms") or 9999))
    return nodes[0] if nodes else None

def _client_outbounds(nodes, uuid_):
    """ÐÑÑÐ±Ð°ÑÐ½Ð´Ñ Ð´Ð»Ñ ÐºÐ»Ð¸ÐµÐ½ÑÐ°: Reality-Ð¼Ð°ÑÑÑÑÑÑ + XHTTP-ÑÐµÐ·ÐµÑÐ².

    ÐÐ°Ð¶Ð´Ð¾Ð¼Ñ Ð¼Ð°ÑÑÑÑÑÑ â ÑÐ²Ð¾Ð¹ ÑÐµÐ³, ÑÑÐ¾Ð±Ñ Ð±Ð°Ð»Ð°Ð½ÑÐ¸ÑÐ¾Ð²ÑÐ¸Ðº Ð¿ÐµÑÐµÐºÐ»ÑÑÐ°Ð» Ð¸Ñ.
    MTProto Ð² Xray Ð½Ðµ Ð²ÑÑÐ°Ð¶Ð°ÐµÑÑÑ, Ð¾Ð½ Ð¾ÑÑÐ°ÑÑÑÑ ÑÐ¾Ð»ÑÐºÐ¾ Ð² Ð¿Ð¾Ð´Ð¿Ð¸ÑÐºÐµ Ð´Ð»Ñ
    Ð²Ð½ÐµÑÐ½Ð¸Ñ ÐºÐ»Ð¸ÐµÐ½ÑÐ¾Ð².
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
                    "users": [{"id": uuid_, "encryption": "none",
                               "flow": "xtls-rprx-vision"}],
                }]},
                "streamSettings": {
                    "network": "raw",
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
    """ÐÐ¾ÑÐ¾Ð²ÑÐ¹ ÐºÐ¾Ð½ÑÐ¸Ð³ Xray Ð´Ð»Ñ Ð½Ð°ÑÐµÐ³Ð¾ ÐºÐ»Ð¸ÐµÐ½ÑÐ°.

    ÐÐ°Ð¶Ð½Ð¾: Ð² ÐºÐ»Ð¸ÐµÐ½ÑÐµ ÑÑÐ¾Ð¸Ñ Ð»ÑÐ³ÐºÐ¾Ðµ ÑÐ´ÑÐ¾ (AndroidLibXrayLite), Ð³Ð´Ðµ Ð½ÐµÑ
    observatory/balancer. ÐÑÐ»Ð¸ Ð¾ÑÐ´Ð°ÑÑ ÐºÐ¾Ð½ÑÐ¸Ð³ Ñ Ð±Ð°Ð»Ð°Ð½ÑÐ¸ÑÐ¾Ð²ÑÐ¸ÐºÐ¾Ð¼, Ð¼Ð°ÑÑÑÑÑ
    Ð½Ðµ ÑÐ°Ð·ÑÐµÑÐ°ÐµÑÑÑ â ÑÑÐ°ÑÐ¸Ðº Ð½Ðµ Ð¸Ð´ÑÑ, ÑÐ¾ÑÑ Ð·Ð½Ð°ÑÐ¾Ðº VPN Ð³Ð¾ÑÐ¸Ñ. ÐÐ¾ÑÑÐ¾Ð¼Ñ
    ÐºÐ¾Ð½ÑÐ¸Ð³ Ð²ÑÐµÐ³Ð´Ð° ÑÐ¾Ð´ÐµÑÐ¶Ð¸Ñ ÐÐÐÐ Ð¼Ð°ÑÑÑÑÑ, Ð° Ð¿ÐµÑÐµÐºÐ»ÑÑÐµÐ½Ð¸Ðµ Ð´ÐµÐ»Ð°ÐµÑ ÐºÐ»Ð¸ÐµÐ½Ñ:
    Ð¾Ð½ Ð¿ÐµÑÐµÐ±Ð¸ÑÐ°ÐµÑ Ð¼Ð°ÑÑÑÑÑÑ Ð¿Ð¾ ÑÐ¿Ð¸ÑÐºÑ routes Ð¸ Ð±ÐµÑÑÑ ÑÐ¾Ñ, ÐºÐ¾ÑÐ¾ÑÑÐ¹ Ð·Ð°ÑÐ°Ð±Ð¾ÑÐ°Ð».
    """
    nodes = [n for n in ordered_nodes(uid)
             if n.get("type") in ("reality", "xhttp")]
    if not nodes:
        return None, None, []
    routes = [str(n.get("name")) for n in nodes]
    chosen = None
    if route:
        chosen = next((n for n in nodes if str(n.get("name")) == route), None)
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
            # gateway Ð¾Ð±ÑÐ·Ð°Ð½ ÑÐ¾Ð²Ð¿Ð°Ð´Ð°ÑÑ Ñ Ð°Ð´ÑÐµÑÐ¾Ð¼, ÐºÐ¾ÑÐ¾ÑÑÐ¹ Android Ð½Ð°Ð·Ð½Ð°ÑÐ°ÐµÑ
            # Ð¸Ð½ÑÐµÑÑÐµÐ¹ÑÑ Ð² VpnService (10.10.0.2/30), Ð¸Ð½Ð°ÑÐµ ÑÐ´ÑÐ¾ Ð½Ðµ Ð±ÐµÑÑÑ fd
            # Ð¸ ÑÑÐ°ÑÐ¸Ðº Ð½Ðµ Ð¸Ð´ÑÑ.
            "settings": {"name": "tun0", "mtu": 1280, "gateway": ["10.10.0.1/30"]},
        }],
        "outbounds": outs + [
            {"tag": "direct", "protocol": "freedom", "settings": {}},
            {"tag": "block", "protocol": "blackhole", "settings": {}},
        ],
        # ÐÐ¸ÐºÐ°ÐºÐ¸Ñ balancers: Ð¿ÐµÑÐ²ÑÐ¹ Ð°ÑÑÐ±Ð°ÑÐ½Ð´ = Ð¼Ð°ÑÑÑÑÑ Ð¿Ð¾ ÑÐ¼Ð¾Ð»ÑÐ°Ð½Ð¸Ñ.
        "routing": {
            "domainStrategy": "AsIs",
            "rules": [
                {"type": "field", "inboundTag": ["tun"], "outboundTag": outs[0]["tag"]},
            ],
        },
    }
    return cfg, name, routes


# ---------------- ÐÐµÐ±: ÑÐ°Ð·ÑÑÐ² Ð·Ð°Ð¼ÐºÐ½ÑÑÐ¾Ð³Ð¾ ÐºÑÑÐ³Ð° ----------------
# ÐÑÐ¾Ð±Ð»ÐµÐ¼Ð°: ÐµÑÐ»Ð¸ VPN ÑÐ°Ð·Ð´Ð°ÑÑÑÑ ÑÐ¾Ð»ÑÐºÐ¾ Ð²Ð½ÑÑÑÐ¸ Telegram, ÑÐ¾ Ð±ÐµÐ· VPN Ð² Telegram Ð½Ðµ Ð¿Ð¾Ð¿Ð°ÑÑÑ.
# Ð ÐµÑÐµÐ½Ð¸Ðµ: Ð¿Ð¾Ð´Ð¿Ð¸ÑÐºÐ° Ð¾ÑÐ´Ð°ÑÑÑÑ Ð¿Ð¾ Ð¾Ð±ÑÑÐ½Ð¾Ð¹ HTTPS-ÑÑÑÐ»ÐºÐµ (ÑÐ°Ð±Ð¾ÑÐ°ÐµÑ Ð¸ Ð±ÐµÐ· Telegram),
# Ð° Ð»ÐµÐ½Ð´Ð¸Ð½Ð³ Ð¿Ð¾Ð´ÑÐºÐ°Ð·ÑÐ²Ð°ÐµÑ: Ð²ÐºÐ»ÑÑÐ¸ÑÐµ VPN Ð¿Ð¾ Ð¿ÑÑÐ¼Ð¾Ð¹ ÑÑÑÐ»ÐºÐµ-ÐºÐ¾Ð½ÑÐ¸Ð³Ñ, Ð·Ð°ÑÐµÐ¼ Ð¾ÑÐºÑÑÐ²Ð°Ð¹ÑÐµ Telegram.

LANDING = """<!doctype html>
<html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>ÐÐ°ÑÐ¸ÑÑÐ½Ð½ÑÐ¹ Ð´Ð¾ÑÑÑÐ¿</title>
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
<h1>ÐÐ°ÑÐ¸ÑÑÐ½Ð½ÑÐ¹ Ð´Ð¾ÑÑÑÐ¿</h1>
<p class="lead">ÐÐµÑÑÐ¾Ð½Ð°Ð»ÑÐ½Ð¾Ðµ ÑÐ¸ÑÑÐ¾Ð²Ð°Ð½Ð½Ð¾Ðµ Ð¿Ð¾Ð´ÐºÐ»ÑÑÐµÐ½Ð¸Ðµ Ðº ÑÐµÑÐ²ÐµÑÐ°Ð¼ ÑÐµÑÐ²Ð¸ÑÐ°. ÐÐ¿Ð»Ð°ÑÐ° Ð² Telegram Stars.</p>

<div class="card">
<h2>ÐÐ°Ðº Ð½Ð°ÑÐ°ÑÑ <span class="pill">3 ÑÐ°Ð³Ð°</span></h2>
<p>ÐÐ¾Ð´Ð¿Ð¸ÑÐºÑ Ð¼Ð¾Ð¶Ð½Ð¾ Ð¿Ð¾Ð»ÑÑÐ¸ÑÑ Ð¸ Ð½Ð°ÑÑÑÐ¾Ð¸ÑÑ <b>Ð´Ð¾ Telegram</b> â ÑÑÑÐ»ÐºÐ¸ Ð½Ð¸Ð¶Ðµ ÑÐ°Ð±Ð¾ÑÐ°ÑÑ Ð² Ð¾Ð±ÑÑÐ½Ð¾Ð¼ Ð±ÑÐ°ÑÐ·ÐµÑÐµ.</p>
<ol>
<li>ÐÑÐºÑÐ¾Ð¹ÑÐµ Ð±Ð¾ÑÐ° <a href="__BOT__" target="_blank">@zashishchenny_dostup_bot</a> Ð¸ Ð½Ð°Ð¶Ð¼Ð¸ÑÐµ Â«ÐÐ¾Ð¿ÑÐ¾Ð±Ð¾Ð²Ð°ÑÑÂ» â Ð²ÑÐ´Ð°Ð´ÑÑ ÑÑÑÐ»ÐºÑ-Ð¿Ð¾Ð´Ð¿Ð¸ÑÐºÑ.</li>
<li>Ð£ÑÑÐ°Ð½Ð¾Ð²Ð¸ÑÐµ ÐºÐ»Ð¸ÐµÐ½Ñ: Android â <b>Happ</b> Ð¸Ð»Ð¸ <b>v2rayNG</b>, iOS â <b>Streisand</b>, Windows/Mac â <b>NekoBox</b> Ð¸Ð»Ð¸ <b>ClashMeta</b>.</li>
<li>Ð ÐºÐ»Ð¸ÐµÐ½ÑÐµ: Â«ÐÐ¾Ð´Ð¿Ð¸ÑÐºÐ¸Â» â Â«+Â» â Ð²ÑÑÐ°Ð²ÑÑÐµ ÑÑÑÐ»ÐºÑ â Ð²ÐºÐ»ÑÑÐ¸ÑÐµ ÑÑÐ¼Ð±Ð»ÐµÑ.</li>
</ol>
<a class="btn" href="__BOT__">ÐÑÐºÑÑÑÑ Ð±Ð¾ÑÐ°</a>
</div>

<div class="card">
<h2>ÐÑÐ»Ð¸ Telegram Ð½Ðµ Ð¾ÑÐºÑÑÐ²Ð°ÐµÑÑÑ</h2>
<p>ÐÑÑÐ¼Ð°Ñ ÑÑÑÐ»ÐºÐ° Ð½Ð° ÐºÐ¾Ð½ÑÐ¸Ð³ÑÑÐ°ÑÐ¸Ñ Ð½Ðµ ÑÑÐµÐ±ÑÐµÑ Telegram â ÐµÑ Ð¼Ð¾Ð¶Ð½Ð¾ Ð¸Ð¼Ð¿Ð¾ÑÑÐ¸ÑÐ¾Ð²Ð°ÑÑ Ð² ÐºÐ»Ð¸ÐµÐ½Ñ ÑÑÐ°Ð·Ñ:</p>
<a class="btn ghost" href="/sub/__UUID__?links=1">Ð¡ÐºÐ°ÑÐ°ÑÑ ÐºÐ¾Ð½ÑÐ¸Ð³ÑÑÐ°ÑÐ¸Ñ (vless, .txt)</a>
<p>ÐÐ° iOS Ð¾ÑÐºÑÐ¾Ð¹ÑÐµ ÑÑÑ ÑÑÑÐ»ÐºÑ Ð² Safari Ð¸ Ð²ÑÐ±ÐµÑÐ¸ÑÐµ Â«ÐÑÐºÑÑÑÑ Ð² StreisandÂ».</p>
</div>

<div class="card">
<h2>ÐÑÐ»Ð¸ ÑÐ¾ÐµÐ´Ð¸Ð½ÐµÐ½Ð¸Ðµ Ð½ÐµÑÑÐ°Ð±Ð¸Ð»ÑÐ½Ð¾</h2>
<p>ÐÐ»Ð¸ÐµÐ½Ñ ÑÐ¼ÐµÐµÑ <b>Ð°Ð²ÑÐ¾Ð¼Ð°ÑÐ¸ÑÐµÑÐºÐ¸ Ð¼ÐµÐ½ÑÑÑ ÑÐµÑÐ²ÐµÑ</b>: Ð·Ð°Ð¼ÐµÑ Ð·Ð°Ð´ÐµÑÐ¶ÐºÐ¸ Ð´Ð¾ Ð²ÑÐµÑ ÑÐ·Ð»Ð¾Ð² Ð¸Ð´ÑÑ Ð² ÑÐ¾Ð½Ðµ.</p>
<ul>
<li>Ð Ð±Ð¾ÑÐµ: <code>/speed</code> â ÑÐµÐºÑÑÐ¸Ðµ Ð·Ð°Ð´ÐµÑÐ¶ÐºÐ¸, <code>/node &lt;Ð¸Ð¼Ñ&gt;</code> â Ð·Ð°ÐºÑÐµÐ¿Ð¸ÑÑ ÑÐµÑÐ²ÐµÑ.</li>
<li>Ð ÐºÐ»Ð¸ÐµÐ½ÑÐµ Ð²ÐºÐ»ÑÑÐ¸ÑÐµ Â«Ð°Ð²ÑÐ¾-Ð²ÑÐ±Ð¾Ñ ÑÐµÑÐ²ÐµÑÐ°Â» â ÑÐ¾Ð³Ð´Ð° Ð¿ÑÐ¸ Ð¾Ð±ÑÑÐ²Ðµ ÑÐ¾ÐµÐ´Ð¸Ð½ÐµÐ½Ð¸Ðµ Ð¿ÐµÑÐµÐºÐ»ÑÑÐ¸ÑÑÑ Ð½Ð° ÑÐµÐ·ÐµÑÐ²Ð½ÑÐ¹ ÑÐ·ÐµÐ».</li>
</ul>
<a class="btn ghost" href="t.me/__BOTNAME__">ÐÑÐ¾Ð²ÐµÑÐ¸ÑÑ ÑÐºÐ¾ÑÐ¾ÑÑÑ Ð² Ð±Ð¾ÑÐµ</a>
</div>

<div class="card">
<h2>Ð¢Ð°ÑÐ¸ÑÑ</h2>
<div class="kv"><span>1 Ð´ÐµÐ½Ñ</span><span>99 â­</span></div>
<div class="kv"><span>7 Ð´Ð½ÐµÐ¹</span><span>100 â­</span></div>
<div class="kv"><span>30 Ð´Ð½ÐµÐ¹</span><span>250 â­</span></div>
<div class="kv"><span>90 Ð´Ð½ÐµÐ¹</span><span>600 â­</span></div>
<div class="kv"><span>365 Ð´Ð½ÐµÐ¹</span><span>2000 â­</span></div>
<p style="margin-top:12px">ÐÐµÑÐ¿Ð»Ð°ÑÐ½ÑÐ¹ ÑÑÐ¸Ð°Ð»: 24 ÑÐ°ÑÐ° / 2 ÐÐ.</p>
</div>

<p class="foot">ÐÐ°Ð½Ð°Ð» Ñ Ð½Ð¾Ð²Ð¾ÑÑÑÐ¼Ð¸ Ð¸ Ð¸Ð½ÑÑÑÑÐºÑÐ¸ÑÐ¼Ð¸: <a href="__CHANNEL__" target="_blank">@zashishchenny_dostup_official</a><br>
ÐÐ¾ÐºÑÐ¼ÐµÐ½ÑÑ: <a href="/offer">Ð¾ÑÐµÑÑÐ°</a> Â· <a href="/privacy">Ð¿Ð¾Ð»Ð¸ÑÐ¸ÐºÐ° Ð´Ð°Ð½Ð½ÑÑ</a> Â· <a href="/aup">Ð¿ÑÐ°Ð²Ð¸Ð»Ð° Ð¸ÑÐ¿Ð¾Ð»ÑÐ·Ð¾Ð²Ð°Ð½Ð¸Ñ</a> Â· <a href="/refund">Ð²Ð¾Ð·Ð²ÑÐ°Ñ</a> Â· <a href="/support">Ð¿Ð¾Ð´Ð´ÐµÑÐ¶ÐºÐ°</a> Â· <a href="/reqs">ÑÐµÐºÐ²Ð¸Ð·Ð¸ÑÑ</a></p>
</div></body></html>"""

DOC_PAGES = {
    "privacy": ("ÐÐ¾Ð»Ð¸ÑÐ¸ÐºÐ° Ð¾Ð±ÑÐ°Ð±Ð¾ÑÐºÐ¸ Ð¿ÐµÑÑÐ¾Ð½Ð°Ð»ÑÐ½ÑÑ Ð´Ð°Ð½Ð½ÑÑ", "ÐÐ°ÐºÐ¸Ðµ Ð´Ð°Ð½Ð½ÑÐµ Ð¾Ð±ÑÐ°Ð±Ð°ÑÑÐ²Ð°ÐµÑ ÑÐµÑÐ²Ð¸Ñ Ð¸ ÐºÐ°Ðº Ð¸Ñ ÑÐ´Ð°Ð»Ð¸ÑÑ.", '<div class="card"><h2>1. ÐÐ°ÐºÐ¸Ðµ Ð´Ð°Ð½Ð½ÑÐµ Ð¾Ð±ÑÐ°Ð±Ð°ÑÑÐ²Ð°ÑÑÑÑ</h2><ul>\n<li>ÐÐ´ÐµÐ½ÑÐ¸ÑÐ¸ÐºÐ°ÑÐ¾Ñ Telegram (Telegram ID), Ð¸Ð¼Ñ Ð¿Ð¾Ð»ÑÐ·Ð¾Ð²Ð°ÑÐµÐ»Ñ Ð¿ÑÐ¸ Ð½Ð°Ð»Ð¸ÑÐ¸Ð¸.</li>\n<li>ÐÐ´ÐµÐ½ÑÐ¸ÑÐ¸ÐºÐ°ÑÐ¾Ñ Ð¿Ð¾Ð´ÐºÐ»ÑÑÐµÐ½Ð¸Ñ (device token) Ð¸ ÑÐµÑÐ½Ð¸ÑÐµÑÐºÐ¸Ð¹ Ð¸Ð´ÐµÐ½ÑÐ¸ÑÐ¸ÐºÐ°ÑÐ¾Ñ ÑÑÑÐ°Ð½Ð¾Ð²ÐºÐ¸.</li>\n<li>ÐÐ°ÑÑ Ð½Ð°ÑÐ°Ð»Ð° Ð¸ Ð¾ÐºÐ¾Ð½ÑÐ°Ð½Ð¸Ñ Ð¾Ð¿Ð»Ð°ÑÐµÐ½Ð½Ð¾Ð³Ð¾ Ð¿ÐµÑÐ¸Ð¾Ð´Ð°, ÑÐ°ÑÐ¸Ñ, ÑÑÐ¼Ð¼Ð° Ð¾Ð¿Ð»Ð°ÑÑ Ð² Stars.</li>\n<li>ÐÐ±ÐµÐ·Ð»Ð¸ÑÐµÐ½Ð½Ð°Ñ ÑÐµÑÐ½Ð¸ÑÐµÑÐºÐ°Ñ ÑÑÐ°ÑÐ¸ÑÑÐ¸ÐºÐ° Ð¿Ð¾Ð´ÐºÐ»ÑÑÐµÐ½Ð¸Ð¹: Ð²ÑÐµÐ¼Ñ, ÑÐ·ÐµÐ», ÑÐµÐ·ÑÐ»ÑÑÐ°Ñ.</li>\n</ul></div>\n<div class="card"><h2>2. Ð¦ÐµÐ»Ð¸ Ð¾Ð±ÑÐ°Ð±Ð¾ÑÐºÐ¸</h2><ul>\n<li>ÐÑÐ´Ð°ÑÐ° Ð¸ ÑÐ¾Ð¿ÑÐ¾Ð²Ð¾Ð¶Ð´ÐµÐ½Ð¸Ðµ Ð´Ð¾ÑÑÑÐ¿Ð° Ðº ÑÐµÑÐ²Ð¸ÑÑ.</li>\n<li>ÐÐ±ÑÐ°Ð±Ð¾ÑÐºÐ° Ð¾Ð¿Ð»Ð°ÑÑ, Ð²Ð¾Ð·Ð²ÑÐ°ÑÐ¾Ð² Ð¸ Ð²ÑÐ´Ð°ÑÐ° ÑÐµÐºÐ°.</li>\n<li>Ð¢ÐµÑÐ½Ð¸ÑÐµÑÐºÐ°Ñ Ð¿Ð¾Ð´Ð´ÐµÑÐ¶ÐºÐ° Ð¸ Ð´Ð¸Ð°Ð³Ð½Ð¾ÑÑÐ¸ÐºÐ° ÐºÐ°ÑÐµÑÑÐ²Ð° ÑÐ¾ÐµÐ´Ð¸Ð½ÐµÐ½Ð¸Ñ.</li>\n</ul></div>\n<div class="card"><h2>3. Ð¡Ð¾Ð´ÐµÑÐ¶Ð¸Ð¼Ð¾Ðµ ÑÑÐ°ÑÐ¸ÐºÐ°</h2><p>Ð¡Ð¾Ð´ÐµÑÐ¶Ð¸Ð¼Ð¾Ðµ Ð¿ÐµÑÐµÐ´Ð°Ð²Ð°ÐµÐ¼ÑÑ Ð´Ð°Ð½Ð½ÑÑ, Ð¿Ð¾ÑÐµÑÐ°ÐµÐ¼ÑÐµ ÑÐ°Ð¹ÑÑ, ÑÐ¾Ð¾Ð±ÑÐµÐ½Ð¸Ñ Ð¸ ÑÐ¾Ð´ÐµÑÐ¶Ð¸Ð¼Ð¾Ðµ ÑÐ°Ð¹Ð»Ð¾Ð² Ð½Ðµ Ð¿ÑÐ¾ÑÐ¼Ð°ÑÑÐ¸Ð²Ð°ÑÑÑÑ, Ð½Ðµ Ð»Ð¾Ð³Ð¸ÑÑÑÑÑÑ Ð¸ Ð½Ðµ ÑÐ¾ÑÑÐ°Ð½ÑÑÑÑÑ. ÐÐ±ÑÐ°Ð±Ð°ÑÑÐ²Ð°ÑÑÑÑ ÑÐ¾Ð»ÑÐºÐ¾ ÑÐµÑÐ½Ð¸ÑÐµÑÐºÐ¸Ðµ Ð¼ÐµÑÐ°Ð´Ð°Ð½Ð½ÑÐµ ÑÐ¾ÐµÐ´Ð¸Ð½ÐµÐ½Ð¸Ñ, Ð½ÐµÐ¾Ð±ÑÐ¾Ð´Ð¸Ð¼ÑÐµ Ð´Ð»Ñ Ð¼Ð°ÑÑÑÑÑÐ¸Ð·Ð°ÑÐ¸Ð¸.</p></div>\n<div class="card"><h2>4. ÐÐµÑÐµÐ´Ð°ÑÐ° ÑÑÐµÑÑÐ¸Ð¼ Ð»Ð¸ÑÐ°Ð¼</h2><p>ÐÐ°Ð½Ð½ÑÐµ Ð½Ðµ Ð¿ÑÐ¾Ð´Ð°ÑÑÑÑ Ð¸ Ð½Ðµ Ð¿ÐµÑÐµÐ´Ð°ÑÑÑÑ ÑÑÐµÑÑÐ¸Ð¼ Ð»Ð¸ÑÐ°Ð¼, ÐºÑÐ¾Ð¼Ðµ ÑÐ»ÑÑÐ°ÐµÐ², Ð¿ÑÐµÐ´ÑÑÐ¼Ð¾ÑÑÐµÐ½Ð½ÑÑ Ð·Ð°ÐºÐ¾Ð½Ð¾Ð¼, Ð° ÑÐ°ÐºÐ¶Ðµ Ð¸Ð½ÑÑÐ°ÑÑÑÑÐºÑÑÑÐ½ÑÐ¼ Ð¿Ð¾ÑÑÐ°Ð²ÑÐ¸ÐºÐ°Ð¼ Ð² Ð¾Ð±ÑÑÐ¼Ðµ, Ð½ÐµÐ¾Ð±ÑÐ¾Ð´Ð¸Ð¼Ð¾Ð¼ Ð´Ð»Ñ ÑÐ°Ð±Ð¾ÑÑ ÑÐµÑÐ²Ð¸ÑÐ° (ÑÐ¾ÑÑÐ¸Ð½Ð³, Ð¿Ð»Ð°ÑÑÐ¶Ð½Ð°Ñ ÑÐ¸ÑÑÐµÐ¼Ð° Telegram).</p></div>\n<div class="card"><h2>5. Ð¡ÑÐ¾ÐºÐ¸ ÑÑÐ°Ð½ÐµÐ½Ð¸Ñ</h2><ul>\n<li>ÐÐ°Ð½Ð½ÑÐµ Ð¾ Ð¿Ð»Ð°ÑÐµÐ¶Ð°Ñ â Ð² ÑÐµÑÐµÐ½Ð¸Ðµ ÑÑÐ¾ÐºÐ¾Ð², ÑÑÑÐ°Ð½Ð¾Ð²Ð»ÐµÐ½Ð½ÑÑ Ð·Ð°ÐºÐ¾Ð½Ð¾Ð´Ð°ÑÐµÐ»ÑÑÑÐ²Ð¾Ð¼ Ð¾ Ð±ÑÑÐ³Ð°Ð»ÑÐµÑÑÐºÐ¾Ð¼ Ð¸ Ð½Ð°Ð»Ð¾Ð³Ð¾Ð²Ð¾Ð¼ ÑÑÑÑÐµ.</li>\n<li>Ð¢ÐµÑÐ½Ð¸ÑÐµÑÐºÐ¸Ðµ Ð¸Ð´ÐµÐ½ÑÐ¸ÑÐ¸ÐºÐ°ÑÐ¾ÑÑ Ð¿Ð¾Ð´ÐºÐ»ÑÑÐµÐ½Ð¸Ñ â Ð´Ð¾ Ð¼Ð¾Ð¼ÐµÐ½ÑÐ° ÑÐ´Ð°Ð»ÐµÐ½Ð¸Ñ ÑÑÑÑÐ½Ð¾Ð¹ Ð·Ð°Ð¿Ð¸ÑÐ¸ Ð¸Ð»Ð¸ 12 Ð¼ÐµÑÑÑÐµÐ² Ð¿Ð¾ÑÐ»Ðµ Ð¿Ð¾ÑÐ»ÐµÐ´Ð½ÐµÐ¹ Ð°ÐºÑÐ¸Ð²Ð½Ð¾ÑÑÐ¸.</li>\n<li>ÐÑÑÐ½Ð°Ð»Ñ Ð¾Ð±ÑÐ°ÑÐµÐ½Ð¸Ð¹ Ð² Ð¿Ð¾Ð´Ð´ÐµÑÐ¶ÐºÑ â Ð´Ð¾ 12 Ð¼ÐµÑÑÑÐµÐ².</li></ul></div>\n<div class="card"><h2>6. ÐÑÐ°Ð²Ð° Ð¿Ð¾Ð»ÑÐ·Ð¾Ð²Ð°ÑÐµÐ»Ñ</h2><p>ÐÐ¾Ð»ÑÐ·Ð¾Ð²Ð°ÑÐµÐ»Ñ Ð²Ð¿ÑÐ°Ð²Ðµ Ð·Ð°Ð¿ÑÐ¾ÑÐ¸ÑÑ ÑÐ²ÐµÐ´ÐµÐ½Ð¸Ñ Ð¾Ð± Ð¾Ð±ÑÐ°Ð±Ð¾ÑÐºÐµ, Ð¿Ð¾ÑÑÐµÐ±Ð¾Ð²Ð°ÑÑ ÑÐ´Ð°Ð»ÐµÐ½Ð¸Ñ Ð´Ð°Ð½Ð½ÑÑ, Ð¾ÑÐ¾Ð·Ð²Ð°ÑÑ ÑÐ¾Ð³Ð»Ð°ÑÐ¸Ðµ Ð½Ð° ÑÐ°ÑÑÑÐ»ÐºÐ¸, Ð° ÑÐ°ÐºÐ¶Ðµ Ð¾ÑÐºÐ°Ð·Ð°ÑÑÑÑ Ð¾Ñ Ð´Ð¾Ð³Ð¾Ð²Ð¾ÑÐ° Ñ Ð²Ð¾Ð·Ð²ÑÐ°ÑÐ¾Ð¼. ÐÐ°Ð¿ÑÐ¾ÑÑ Ð½Ð°Ð¿ÑÐ°Ð²Ð»ÑÑÑÑÑ ÑÐµÑÐµÐ· Ð±Ð¾Ñ Ð² ÑÐ°Ð·Ð´ÐµÐ»Ðµ Ð¿Ð¾Ð´Ð´ÐµÑÐ¶ÐºÐ¸.</p></div>\n<div class="card"><h2>7. Ð¡Ð¾Ð³Ð»Ð°ÑÐ¸Ðµ Ð½Ð° ÑÐ°ÑÑÑÐ»ÐºÐ¸</h2><p>ÐÐ½ÑÐ¾ÑÐ¼Ð°ÑÐ¸Ð¾Ð½Ð½ÑÐµ ÑÐ¾Ð¾Ð±ÑÐµÐ½Ð¸Ñ Ð¾ ÑÐ¾ÑÑÐ¾ÑÐ½Ð¸Ð¸ ÑÐµÑÐ²Ð¸ÑÐ° Ð¸ Ð½Ð¾Ð²ÑÑ Ð²ÐµÑÑÐ¸ÑÑ ÐºÐ»Ð¸ÐµÐ½ÑÐ° Ð¿ÑÐ¸ÑÐ¾Ð´ÑÑ Ð¿Ð¾ Ð¿Ð¾Ð´Ð¿Ð¸ÑÐºÐµ Ð² ÐºÐ°Ð½Ð°Ð»Ðµ. ÐÐµÑÑÐ¾Ð½Ð°Ð»ÑÐ½ÑÐµ ÑÐµÐºÐ»Ð°Ð¼Ð½ÑÐµ ÑÐ°ÑÑÑÐ»ÐºÐ¸ Ð½Ðµ Ð¸ÑÐ¿Ð¾Ð»ÑÐ·ÑÑÑÑÑ. Ð¡Ð¾Ð³Ð»Ð°ÑÐ¸Ðµ Ð½Ð° Ð»ÑÐ±ÑÐµ Ð¾ÑÐ´ÐµÐ»ÑÐ½ÑÐµ ÑÐ°ÑÑÑÐ»ÐºÐ¸ Ð·Ð°Ð¿ÑÐ°ÑÐ¸Ð²Ð°ÐµÑÑÑ ÑÐ²Ð½Ð¾ Ð¸ Ð¾ÑÐ·ÑÐ²Ð°ÐµÑÑÑ Ð² Ð»ÑÐ±Ð¾Ð¹ Ð¼Ð¾Ð¼ÐµÐ½Ñ.</p></div>\n<div class="card"><h2>8. ÐÐ·Ð¼ÐµÐ½ÐµÐ½Ð¸Ñ</h2><p>ÐÐ¾Ð²Ð°Ñ ÑÐµÐ´Ð°ÐºÑÐ¸Ñ Ð¿ÑÐ±Ð»Ð¸ÐºÑÐµÑÑÑ Ð¿Ð¾ ÑÑÐ¾Ð¹ ÑÑÑÐ»ÐºÐµ Ð¸ Ð´ÐµÐ¹ÑÑÐ²ÑÐµÑ Ñ Ð¼Ð¾Ð¼ÐµÐ½ÑÐ° Ð¿ÑÐ±Ð»Ð¸ÐºÐ°ÑÐ¸Ð¸. ÐÑÐ¾Ð´Ð¾Ð»Ð¶ÐµÐ½Ð¸Ðµ Ð¸ÑÐ¿Ð¾Ð»ÑÐ·Ð¾Ð²Ð°Ð½Ð¸Ñ ÑÐµÑÐ²Ð¸ÑÐ° Ð¾Ð·Ð½Ð°ÑÐ°ÐµÑ ÑÐ¾Ð³Ð»Ð°ÑÐ¸Ðµ Ñ Ð½Ð¾Ð²Ð¾Ð¹ ÑÐµÐ´Ð°ÐºÑÐ¸ÐµÐ¹.</p></div>\n<small>Ð ÐµÐ´Ð°ÐºÑÐ¸Ñ Ð¾Ñ 4 Ð´ÐµÐºÐ°Ð±ÑÑ 2026 Ð³.</small>'),
    "aup": ("ÐÑÐ°Ð²Ð¸Ð»Ð° Ð´Ð¾Ð¿ÑÑÑÐ¸Ð¼Ð¾Ð³Ð¾ Ð¸ÑÐ¿Ð¾Ð»ÑÐ·Ð¾Ð²Ð°Ð½Ð¸Ñ", "Ð£ÑÐ»Ð¾Ð²Ð¸Ñ Ð¸ÑÐ¿Ð¾Ð»ÑÐ·Ð¾Ð²Ð°Ð½Ð¸Ñ ÑÐµÑÐ²Ð¸ÑÐ°.", '<div class="card"><h2>1. ÐÐ°Ð·Ð½Ð°ÑÐµÐ½Ð¸Ðµ ÑÐµÑÐ²Ð¸ÑÐ°</h2><p>Ð¡ÐµÑÐ²Ð¸Ñ Ð¿ÑÐµÐ´Ð¾ÑÑÐ°Ð²Ð»ÑÐµÑ Ð¿ÐµÑÑÐ¾Ð½Ð°Ð»ÑÐ½Ð¾Ðµ ÑÐ¸ÑÑÐ¾Ð²Ð°Ð½Ð½Ð¾Ðµ Ð¿Ð¾Ð´ÐºÐ»ÑÑÐµÐ½Ð¸Ðµ Ðº ÑÐµÑÐ²ÐµÑÐ°Ð¼ Ð¾Ð¿ÐµÑÐ°ÑÐ¾ÑÐ° Ð´Ð»Ñ Ð·Ð°ÑÐ¸ÑÑ ÑÑÐ°ÑÐ¸ÐºÐ° Ð² Ð¿ÑÐ±Ð»Ð¸ÑÐ½ÑÑ ÑÐµÑÑÑ.</p></div>\n<div class="card"><h2>2. ÐÐ°Ð¿ÑÐµÑÑÐ½Ð½ÑÐµ Ð´ÐµÐ¹ÑÑÐ²Ð¸Ñ</h2><ul>\n<li>ÐÑÐ¿Ð¾Ð»ÑÐ·Ð¾Ð²Ð°Ð½Ð¸Ðµ ÑÐµÑÐ²Ð¸ÑÐ° Ð´Ð»Ñ Ð»ÑÐ±ÑÑ Ð¿ÑÐ¾ÑÐ¸Ð²Ð¾Ð¿ÑÐ°Ð²Ð½ÑÑ Ð´ÐµÐ¹ÑÑÐ²Ð¸Ð¹.</li>\n<li>Ð Ð°ÑÐ¿ÑÐ¾ÑÑÑÐ°Ð½ÐµÐ½Ð¸Ðµ Ð½ÐµÐ»ÐµÐ³Ð°Ð»ÑÐ½Ð¾Ð³Ð¾ ÐºÐ¾Ð½ÑÐµÐ½ÑÐ°, ÑÐ¿Ð°Ð¼Ð°, ÑÐ¸ÑÐ¸Ð½Ð³Ð° Ð¸ Ð²ÑÐµÐ´Ð¾Ð½Ð¾ÑÐ½Ð¾Ð³Ð¾ ÐºÐ¾Ð´Ð°.</li>\n<li>ÐÐµÑÐµÐ´Ð°ÑÐ° ÑÑÑÐ»ÐºÐ¸-Ð¿Ð¾Ð´Ð¿Ð¸ÑÐºÐ¸ Ð¸ ÑÑÑÑÐ½ÑÑ Ð´Ð°Ð½Ð½ÑÑ ÑÑÐµÑÑÐ¸Ð¼ Ð»Ð¸ÑÐ°Ð¼.</li>\n<li>Ð¡ÐºÐ°Ð½Ð¸ÑÐ¾Ð²Ð°Ð½Ð¸Ðµ, Ð°Ð²ÑÐ¾Ð¼Ð°ÑÐ¸Ð·Ð¸ÑÐ¾Ð²Ð°Ð½Ð½ÑÐµ Ð°ÑÐ°ÐºÐ¸, Ð´ÐµÐ°Ð½Ð¾Ð½Ð¸Ð¼Ð¸Ð·Ð°ÑÐ¸Ñ Ð¸ ÑÐ¾Ð·Ð´Ð°Ð½Ð¸Ðµ Ð½Ð°Ð³ÑÑÐ·ÐºÐ¸ ÑÐ²ÐµÑÑ Ð¾Ð±ÑÑÐ½Ð¾Ð³Ð¾ Ð¸ÑÐ¿Ð¾Ð»ÑÐ·Ð¾Ð²Ð°Ð½Ð¸Ñ.</li>\n<li>ÐÐ±ÑÐ¾Ð´ Ð¾Ð³ÑÐ°Ð½Ð¸ÑÐµÐ½Ð¸Ð¹, ÑÑÑÐ°Ð½Ð¾Ð²Ð»ÐµÐ½Ð½ÑÑ Ð¾Ð¿ÐµÑÐ°ÑÐ¾ÑÐ¾Ð¼ ÑÐ²ÑÐ·Ð¸ Ð¸Ð»Ð¸ Ð²Ð»Ð°Ð´ÐµÐ»ÑÑÐ°Ð¼Ð¸ ÑÐµÑÐµÐ¹ Ð¸ ÑÐµÑÐ²Ð¸ÑÐ¾Ð².</li>\n<li>ÐÐµÑÐµÐ¿ÑÐ¾Ð´Ð°Ð¶Ð°, Ð¿ÐµÑÐµÑÑÑÑÐ¿ÐºÐ° Ð¸ Ð¿ÑÐ±Ð»Ð¸ÐºÐ°ÑÐ¸Ñ Ð´Ð¾ÑÑÑÐ¿Ð°.</li>\n<li>ÐÑÐ¿Ð¾Ð»ÑÐ·Ð¾Ð²Ð°Ð½Ð¸Ðµ ÑÐµÑÐ²Ð¸ÑÐ° Ð´Ð»Ñ Ð°Ð²ÑÐ¾Ð¼Ð°ÑÐ¸Ð·Ð¸ÑÐ¾Ð²Ð°Ð½Ð½ÑÑ ÑÐ¸ÑÑÐµÐ¼ Ð¸ Ð¼Ð°ÑÑÐ¾Ð²ÑÑ ÑÐ°ÑÑÑÐ»Ð¾Ðº.</li>\n</ul></div>\n<div class="card"><h2>3. ÐÐ³ÑÐ°Ð½Ð¸ÑÐµÐ½Ð¸Ðµ ÑÐºÐ¾ÑÐ¾ÑÑÐ¸</h2><p>Ð¡ÐºÐ¾ÑÐ¾ÑÑÑ Ð¾Ð³ÑÐ°Ð½Ð¸ÑÐµÐ½Ð° Ð² ÑÐ°Ð¼ÐºÐ°Ñ ÑÐ°ÑÐ¸ÑÐ°. ÐÐ¿ÐµÑÐ°ÑÐ¾Ñ Ð²Ð¿ÑÐ°Ð²Ðµ ÑÐ½Ð¸Ð·Ð¸ÑÑ ÑÐºÐ¾ÑÐ¾ÑÑÑ Ð¸Ð»Ð¸ Ð¿ÑÐ¸Ð¾ÑÑÐ°Ð½Ð¾Ð²Ð¸ÑÑ Ð´Ð¾ÑÑÑÐ¿ Ð¿ÑÐ¸ ÑÑÑÐ¾Ð¹ÑÐ¸Ð²Ð¾Ð¼ Ð¿ÑÐµÐ²ÑÑÐµÐ½Ð¸Ð¸ Ð»Ð¸Ð¼Ð¸ÑÐ° Ð¸ ÑÐ°ÑÐ°ÐºÑÐµÑÐ½ÑÑ Ð¿ÑÐ¸Ð·Ð½Ð°ÐºÐ°Ñ Ð·Ð»Ð¾ÑÐ¿Ð¾ÑÑÐµÐ±Ð»ÐµÐ½Ð¸Ñ.</p></div>\n<div class="card"><h2>4. ÐÐ³ÑÐ°Ð½Ð¸ÑÐµÐ½Ð¸Ðµ Ð¾ÑÐ²ÐµÑÑÑÐ²ÐµÐ½Ð½Ð¾ÑÑÐ¸</h2><p>ÐÐ¿ÐµÑÐ°ÑÐ¾Ñ Ð½Ðµ Ð¾ÑÐ²ÐµÑÐ°ÐµÑ Ð·Ð° ÑÐ±ÑÑÐºÐ¸, Ð²Ð¾Ð·Ð½Ð¸ÐºÑÐ¸Ðµ Ð² ÑÐµÐ·ÑÐ»ÑÑÐ°ÑÐµ Ð¸ÑÐ¿Ð¾Ð»ÑÐ·Ð¾Ð²Ð°Ð½Ð¸Ñ ÑÐµÑÐ²Ð¸ÑÐ°, Ð²ÐºÐ»ÑÑÐ°Ñ Ð½ÐµÐ´Ð¾ÑÑÑÐ¿Ð½Ð¾ÑÑÑ Ð¾ÑÐ´ÐµÐ»ÑÐ½ÑÑ ÑÐµÑÑÑÑÐ¾Ð² Ð¸ Ð¸Ð·Ð¼ÐµÐ½ÐµÐ½Ð¸Ñ ÑÐµÑÐµÐ²Ð¾Ð¹ Ð¸Ð½ÑÑÐ°ÑÑÑÑÐºÑÑÑÑ.</p></div>\n<div class="card"><h2>5. ÐÑÐ°Ð²Ð¾Ð¿ÑÐ¸Ð¼ÐµÐ½ÐµÐ½Ð¸Ðµ</h2><p>ÐÑÐ°Ð²Ð¸Ð»Ð° Ð´ÐµÐ¹ÑÑÐ²ÑÑÑ Ð² Ð¾ÑÐ½Ð¾ÑÐµÐ½Ð¸Ð¸ Ð²ÑÐµÑ Ð¿Ð¾Ð»ÑÐ·Ð¾Ð²Ð°ÑÐµÐ»ÐµÐ¹ ÑÐµÑÐ²Ð¸ÑÐ° Ð¸ ÑÐ²Ð»ÑÑÑÑÑ Ð¾Ð±ÑÐ·Ð°ÑÐµÐ»ÑÐ½ÑÐ¼Ð¸. ÐÐ°ÑÑÑÐµÐ½Ð¸Ðµ Ð¿ÑÐ°Ð²Ð¸Ð» ÑÐ²Ð»ÑÐµÑÑÑ Ð¾ÑÐ½Ð¾Ð²Ð°Ð½Ð¸ÐµÐ¼ Ð´Ð»Ñ Ð¿ÑÐµÐºÑÐ°ÑÐµÐ½Ð¸Ñ Ð´Ð¾ÑÑÑÐ¿Ð° Ð±ÐµÐ· Ð²Ð¾Ð·Ð²ÑÐ°ÑÐ° Ð¾Ð¿Ð»Ð°ÑÐµÐ½Ð½Ð¾Ð³Ð¾ Ð¿ÐµÑÐ¸Ð¾Ð´Ð°, Ð° ÑÐ°ÐºÐ¶Ðµ Ð´Ð»Ñ Ð¾Ð±ÑÐ°ÑÐµÐ½Ð¸Ñ Ð² Ð¿ÑÐ°Ð²Ð¾Ð¾ÑÑÐ°Ð½Ð¸ÑÐµÐ»ÑÐ½ÑÐµ Ð¾ÑÐ³Ð°Ð½Ñ Ð² ÑÐ»ÑÑÐ°ÑÑ, Ð¿ÑÐµÐ´ÑÑÐ¼Ð¾ÑÑÐµÐ½Ð½ÑÑ Ð·Ð°ÐºÐ¾Ð½Ð¾Ð¼.</p></div>\n<small>Ð ÐµÐ´Ð°ÐºÑÐ¸Ñ Ð¾Ñ 4 Ð´ÐµÐºÐ°Ð±ÑÑ 2026 Ð³.</small>'),
    "refund": ("Ð£ÑÐ»Ð¾Ð²Ð¸Ñ Ð²Ð¾Ð·Ð²ÑÐ°ÑÐ°", "ÐÐ¾Ð³Ð´Ð° Ð¸ ÐºÐ°Ðº Ð²Ð¾Ð·Ð²ÑÐ°ÑÐ°ÐµÑÑÑ Ð¾Ð¿Ð»Ð°ÑÐ°.", '<div class="card"><h2>ÐÐ¾Ð³Ð´Ð° Ð²Ð¾Ð·Ð²ÑÐ°ÑÐ°ÐµÑÑÑ Ð¾Ð¿Ð»Ð°ÑÐ°</h2><ul>\n<li>ÐÑÐ»Ð¸ ÑÐµÑÐ½Ð¸ÑÐµÑÐºÐ¸ Ð½ÐµÐ²Ð¾Ð·Ð¼Ð¾Ð¶Ð½Ð¾ Ð¿ÑÐµÐ´Ð¾ÑÑÐ°Ð²Ð¸ÑÑ Ð´Ð¾ÑÑÑÐ¿ Ð¿Ð¾ Ð¿ÑÐ¸ÑÐ¸Ð½Ð°Ð¼ Ð¾Ð¿ÐµÑÐ°ÑÐ¾ÑÐ° â Ð²Ð¾Ð·Ð²ÑÐ°ÑÐ°ÐµÑÑÑ Ð½ÐµÐ¸ÑÐ¿Ð¾Ð»ÑÐ·Ð¾Ð²Ð°Ð½Ð½ÑÐ¹ Ð¿ÐµÑÐ¸Ð¾Ð´ Ð¿ÑÐ¾Ð¿Ð¾ÑÑÐ¸Ð¾Ð½Ð°Ð»ÑÐ½Ð¾ Ð¾ÑÑÐ°ÑÐºÑ.</li>\n<li>ÐÑÐ»Ð¸ Ð´Ð¾ÑÑÑÐ¿ Ð½Ðµ Ð±ÑÐ» Ð²ÑÐ´Ð°Ð½ (Ð½Ðµ Ð²ÑÐ´Ð°Ð½Ð° ÑÑÑÐ»ÐºÐ°-Ð¿Ð¾Ð´Ð¿Ð¸ÑÐºÐ°, Ð½Ðµ Ð°ÐºÑÐ¸Ð²Ð¸ÑÐ¾Ð²Ð°Ð½ ÐºÐ»Ð¸ÐµÐ½Ñ) â Ð²Ð¾Ð·Ð²ÑÐ°ÑÐ°ÐµÑÑÑ Ð¿Ð¾Ð»Ð½Ð°Ñ ÑÑÐ¼Ð¼Ð°.</li>\n<li>Ð ÑÐµÑÐµÐ½Ð¸Ðµ 7 Ð´Ð½ÐµÐ¹ Ñ Ð¿ÐµÑÐ²Ð¾Ð¹ Ð¾Ð¿Ð»Ð°ÑÑ Ð´Ð¾ÑÑÑÐ¿ÐµÐ½ Ð²Ð¾Ð·Ð²ÑÐ°Ñ Stars Ð¿Ð¾ ÐºÐ¾Ð¼Ð°Ð½Ð´Ðµ Ð² Ð±Ð¾ÑÐµ. ÐÐ¾Ð·Ð²ÑÐ°Ñ Ð¾Ð·Ð½Ð°ÑÐ°ÐµÑ Ð¾ÑÐ·ÑÐ² Ð´Ð¾ÑÑÑÐ¿Ð°.</li>\n<li>ÐÐ¾Ð·Ð²ÑÐ°Ñ Ð¿ÑÐ¾Ð¸Ð·Ð²Ð¾Ð´Ð¸ÑÑÑ ÑÐµÐ¼ Ð¶Ðµ ÑÐ¿Ð¾ÑÐ¾Ð±Ð¾Ð¼, ÐºÐ¾ÑÐ¾ÑÑÐ¼ Ð±ÑÐ»Ð° ÑÐ¾Ð²ÐµÑÑÐµÐ½Ð° Ð¾Ð¿Ð»Ð°ÑÐ°, â Ð½Ð° Ð±Ð°Ð»Ð°Ð½Ñ Telegram Ð² Stars.</li>\n</ul></div>\n<div class="card"><h2>ÐÐ°Ðº Ð¾ÑÐ¾ÑÐ¼Ð¸ÑÑ</h2><p>ÐÐ¾Ð¼Ð°Ð½Ð´Ð° <code>/refund</code> Ð² Ð±Ð¾ÑÐµ. ÐÐ±ÑÐ°ÑÐµÐ½Ð¸Ñ Ð¿ÑÐ¸Ð½Ð¸Ð¼Ð°ÑÑÑÑ Ð² ÑÐµÑÐµÐ½Ð¸Ðµ 24 ÑÐ°ÑÐ¾Ð² Ñ Ð¼Ð¾Ð¼ÐµÐ½ÑÐ° Ð¾Ð¿Ð»Ð°ÑÑ Ð¸ Ð² ÑÐµÑÐµÐ½Ð¸Ðµ 7 Ð´Ð½ÐµÐ¹ Ñ Ð¿ÐµÑÐ²Ð¾Ð¹ Ð¾Ð¿Ð»Ð°ÑÑ. Ð Ð¾Ð±ÑÐ°ÑÐµÐ½Ð¸Ð¸ ÑÐºÐ°Ð¶Ð¸ÑÐµ ÑÐ°ÑÐ¸Ñ Ð¸ Ð´Ð°ÑÑ Ð¾Ð¿Ð»Ð°ÑÑ â Ð±Ð¾Ñ Ð¿Ð¾Ð´ÑÑÐ°Ð²Ð¸Ñ Ð´Ð°Ð½Ð½ÑÐµ ÑÐ°Ð¼.</p></div>\n<div class="card"><h2>Ð§ÐµÐºÐ¸</h2><p>ÐÐ¿ÐµÑÐ°ÑÐ¾Ñ Ð¿ÑÐ¸Ð¼ÐµÐ½ÑÐµÑ ÑÐµÐ¶Ð¸Ð¼ ÐÐÐ (Ð½Ð°Ð»Ð¾Ð³ Ð½Ð° Ð¿ÑÐ¾ÑÐµÑÑÐ¸Ð¾Ð½Ð°Ð»ÑÐ½ÑÐ¹ Ð´Ð¾ÑÐ¾Ð´). Ð§ÐµÐº ÑÐ¾ÑÐ¼Ð¸ÑÑÐµÑÑÑ Ð¿Ð¾ Ð·Ð°Ð¿ÑÐ¾ÑÑ Ð² Ð¿Ð¾Ð´Ð´ÐµÑÐ¶ÐºÑ Ð¸ Ð²ÑÐ´Ð°ÑÑÑÑ Ð½Ð° ÑÐ¾Ñ Ð¶Ðµ Telegram-Ð°ÐºÐºÐ°ÑÐ½Ñ, Ñ ÐºÐ¾ÑÐ¾ÑÐ¾Ð³Ð¾ Ð¿ÑÐ¾Ð¸Ð·Ð²ÐµÐ´ÐµÐ½Ð° Ð¾Ð¿Ð»Ð°ÑÐ°.</p></div>\n<div class="card"><h2>Ð¡ÑÐ¾ÐºÐ¸</h2><p>ÐÐ¾Ð·Ð²ÑÐ°Ñ Stars Ð¾Ð±ÑÐ°Ð±Ð°ÑÑÐ²Ð°ÐµÑÑÑ Ð°Ð²ÑÐ¾Ð¼Ð°ÑÐ¸ÑÐµÑÐºÐ¸ Ð² ÑÐµÑÐµÐ½Ð¸Ðµ 24 ÑÐ°ÑÐ¾Ð² Ñ Ð¼Ð¾Ð¼ÐµÐ½ÑÐ° Ð¾Ð±ÑÐ°ÑÐµÐ½Ð¸Ñ. ÐÐ¾Ð¿ÑÐ¾ÑÑ Ð¿Ð¾ ÑÐ¶Ðµ Ð²Ð¾Ð·Ð²ÑÐ°ÑÑÐ½Ð½ÑÐ¼ Ð¿Ð»Ð°ÑÐµÐ¶Ð°Ð¼ â ÑÐµÑÐµÐ· Ð¿Ð¾Ð´Ð´ÐµÑÐ¶ÐºÑ Ð² Ð±Ð¾ÑÐµ.</p></div>\n<small>Ð ÐµÐ´Ð°ÐºÑÐ¸Ñ Ð¾Ñ 4 Ð´ÐµÐºÐ°Ð±ÑÑ 2026 Ð³.</small>'),
    "support": ("ÐÐ¾Ð´Ð´ÐµÑÐ¶ÐºÐ°", "ÐÐ°Ðº Ð¾Ð±ÑÐ°ÑÐ¸ÑÑÑÑ Ð¸ ÑÑÐ¾ Ð¿ÑÐ¸Ð»Ð¾Ð¶Ð¸ÑÑ.", '<div class="card"><h2>ÐÐ°Ðº Ð¾Ð±ÑÐ°ÑÐ¸ÑÑÑÑ</h2><p>ÐÐ¾Ð¼Ð°Ð½Ð´Ð° <code>/support</code> Ð² Ð±Ð¾ÑÐµ @zashishchenny_dostup_bot. ÐÑÐ²ÐµÑ Ð¿ÑÐ¸ÑÐ¾Ð´Ð¸Ñ Ð² ÑÐ¾Ñ Ð¶Ðµ ÑÐ°Ñ.</p></div>\n<div class="card"><h2>Ð§Ð°ÑÑÑÐµ Ð²Ð¾Ð¿ÑÐ¾ÑÑ</h2><ul>\n<li><b>ÐÐµ Ð¿Ð¾Ð´ÐºÐ»ÑÑÐ°ÐµÑÑÑ</b> â Ð²ÑÐ¿Ð¾Ð»Ð½Ð¸ÑÐµ Â«ÐÑÐ¾Ð²ÐµÑÐ¸ÑÑÂ» Ð² Ð¿ÑÐ¸Ð»Ð¾Ð¶ÐµÐ½Ð¸Ð¸, Ð²ÐºÐ»Ð°Ð´ÐºÐ° Â«Ð£ÑÐ¸Ð»Ð¸ÑÑÂ», Ð¸ Ð¿ÑÐ¸ÑÐ»Ð¸ÑÐµ ÑÐµÐ·ÑÐ»ÑÑÐ°Ñ.</li>\n<li><b>ÐÑÐ¸Ð±ÐºÐ° Â«ÐÐµÑ ÑÐ²ÑÐ·Ð¸ Ñ ÑÐµÑÐ²ÐµÑÐ¾Ð¼: timeoutÂ»</b> â ÑÑÐ¾ Ð¼Ð¾Ð±Ð¸Ð»ÑÐ½Ð°Ñ ÑÐµÑÑ, Ð° Ð½Ðµ ÑÐµÑÐ²Ð¸Ñ: ÐºÐ»Ð¸ÐµÐ½Ñ Ð¿Ð¾Ð²ÑÐ¾ÑÑÐµÑ Ð·Ð°Ð¿ÑÐ¾Ñ Ð°Ð²ÑÐ¾Ð¼Ð°ÑÐ¸ÑÐµÑÐºÐ¸, Ð¿Ð¾Ð²ÑÐ¾ÑÐ¸ÑÐµ ÑÐµÑÐµÐ· Ð¼Ð¸Ð½ÑÑÑ Ð¸Ð»Ð¸ ÑÐ¼ÐµÐ½Ð¸ÑÐµ ÑÐµÑÑ.</li>\n<li><b>ÐÐ´Ð½Ð¾Ð²ÑÐµÐ¼ÐµÐ½Ð½Ð¾ Ñ Ð´ÑÑÐ³Ð¸Ð¼ VPN</b> â Android ÑÐ°Ð·ÑÐµÑÐ°ÐµÑ ÑÐ¾Ð»ÑÐºÐ¾ Ð¾Ð´Ð¸Ð½ VPN: Ð¾ÑÐºÐ»ÑÑÐ¸ÑÐµ Proton VPN Ð¸ Ð´ÑÑÐ³Ð¸Ðµ ÐºÐ»Ð¸ÐµÐ½ÑÑ.</li>\n<li><b>ÐÐµ Ð¾ÑÐºÑÑÐ²Ð°ÐµÑÑÑ Telegram</b> â ÑÐ½Ð°ÑÐ°Ð»Ð° Ð²ÐºÐ»ÑÑÐ¸ÑÐµ Ð¿Ð¾Ð´ÐºÐ»ÑÑÐµÐ½Ð¸Ðµ Ð² Ð¿ÑÐ¸Ð»Ð¾Ð¶ÐµÐ½Ð¸Ð¸, Ð·Ð°ÑÐµÐ¼ Ð¾ÑÐºÑÑÐ²Ð°Ð¹ÑÐµ Telegram.</li>\n<li><b>ÐÑÐ¾Ð¿Ð°Ð» Ð´Ð¾ÑÑÑÐ¿</b> â ÐºÐ¾Ð¼Ð°Ð½Ð´Ð° <code>/my</code> Ð¿Ð¾ÐºÐ°Ð·ÑÐ²Ð°ÐµÑ ÑÐµÐºÑÑÐ¸Ð¹ Ð¿ÐµÑÐ¸Ð¾Ð´ Ð¸ ÑÑÐ°ÑÑÑ.</li>\n<li><b>ÐÐ¾Ð·Ð²ÑÐ°Ñ</b> â ÐºÐ¾Ð¼Ð°Ð½Ð´Ð° <code>/refund</code>, ÑÑÐ»Ð¾Ð²Ð¸Ñ Ð½Ð° ÑÑÑÐ°Ð½Ð¸ÑÐµ Ð²Ð¾Ð·Ð²ÑÐ°ÑÐ°.</li>\n</ul></div>\n<div class="card"><h2>Ð§ÑÐ¾ Ð¿ÑÐ¸Ð»Ð¾Ð¶Ð¸ÑÑ Ðº Ð¾Ð±ÑÐ°ÑÐµÐ½Ð¸Ñ</h2><ul>\n<li>Ð¢ÐµÐºÑÑ Ð¾ÑÐ¸Ð±ÐºÐ¸ Ð¸Ð· Ð¿ÑÐ¸Ð»Ð¾Ð¶ÐµÐ½Ð¸Ñ.</li>\n<li>Ð ÐµÐ·ÑÐ»ÑÑÐ°Ñ ÐºÐ¾Ð¼Ð°Ð½Ð´Ñ <code>/status</code> Ð² Ð±Ð¾ÑÐµ.</li>\n<li>Ð¢ÐµÐºÑÑ ÐºÐ¾Ð¼Ð°Ð½Ð´Ñ <code>/speed</code> â ÑÐ¾ ÑÐ¿Ð¸ÑÐºÐ¾Ð¼ Ð·Ð°Ð´ÐµÑÐ¶ÐµÐº Ð´Ð¾ ÑÐ·Ð»Ð¾Ð².</li>\n</ul><p>ÐÐµ Ð¿ÑÐ¸ÑÑÐ»Ð°Ð¹ÑÐµ Ð¿Ð°ÑÐ¾Ð»Ð¸, ÐºÐ¾Ð´Ñ Ð¸ ÑÐ¾Ð´ÐµÑÐ¶Ð¸Ð¼Ð¾Ðµ Ð²Ð°ÑÐ¸Ñ Ð¿ÐµÑÐµÐ¿Ð¸ÑÐ¾Ðº â Ð¾Ð¿ÐµÑÐ°ÑÐ¾Ñ Ð¸Ñ Ð½Ðµ Ð·Ð°Ð¿ÑÐ°ÑÐ¸Ð²Ð°ÐµÑ.</p></div>\n<small>Ð ÐµÐ´Ð°ÐºÑÐ¸Ñ Ð¾Ñ 4 Ð´ÐµÐºÐ°Ð±ÑÑ 2026 Ð³.</small>'),
    "reqs": ("Ð ÐµÐºÐ²Ð¸Ð·Ð¸ÑÑ Ð¸ÑÐ¿Ð¾Ð»Ð½Ð¸ÑÐµÐ»Ñ", "ÐÑÐ¾ Ð¾ÐºÐ°Ð·ÑÐ²Ð°ÐµÑ ÑÑÐ»ÑÐ³Ñ Ð¸ ÐºÐ°Ðº Ñ Ð½Ð¸Ð¼ ÑÐ²ÑÐ·Ð°ÑÑÑÑ.", '<div class="card"><h2>ÐÑÐ¿Ð¾Ð»Ð½Ð¸ÑÐµÐ»Ñ</h2><p>__OPERATOR__</p><p>Ð ÐµÐ¶Ð¸Ð¼ Ð½Ð°Ð»Ð¾Ð³Ð¾Ð¾Ð±Ð»Ð¾Ð¶ÐµÐ½Ð¸Ñ: ÐÐÐ (Ð½Ð°Ð»Ð¾Ð³ Ð½Ð° Ð¿ÑÐ¾ÑÐµÑÑÐ¸Ð¾Ð½Ð°Ð»ÑÐ½ÑÐ¹ Ð´Ð¾ÑÐ¾Ð´). ÐÐÐ: __INN__</p></div>\n<div class="card"><h2>Ð¡Ð²ÑÐ·Ñ</h2><p>ÐÐ¾Ð´Ð´ÐµÑÐ¶ÐºÐ° â ÑÐµÑÐµÐ· Ð±Ð¾Ñ @zashishchenny_dostup_bot (ÐºÐ¾Ð¼Ð°Ð½Ð´Ð° /support). ÐÑÐ¸ÑÐ¸Ð°Ð»ÑÐ½ÑÐ¹ ÐºÐ°Ð½Ð°Ð» â @zashishchenny_dostup_official.</p></div>\n<div class="card"><h2>ÐÐ¾ÐºÑÐ¼ÐµÐ½ÑÑ ÑÐµÑÐ²Ð¸ÑÐ°</h2><ul>\n<li><a href="/offer">ÐÑÐµÑÑÐ° Ð¸ Ð¿ÑÐ°Ð²Ð¸Ð»Ð° Ð¸ÑÐ¿Ð¾Ð»ÑÐ·Ð¾Ð²Ð°Ð½Ð¸Ñ</a></li>\n<li><a href="/privacy">ÐÐ¾Ð»Ð¸ÑÐ¸ÐºÐ° Ð¾Ð±ÑÐ°Ð±Ð¾ÑÐºÐ¸ Ð¿ÐµÑÑÐ¾Ð½Ð°Ð»ÑÐ½ÑÑ Ð´Ð°Ð½Ð½ÑÑ</a></li>\n<li><a href="/aup">ÐÑÐ°Ð²Ð¸Ð»Ð° Ð´Ð¾Ð¿ÑÑÑÐ¸Ð¼Ð¾Ð³Ð¾ Ð¸ÑÐ¿Ð¾Ð»ÑÐ·Ð¾Ð²Ð°Ð½Ð¸Ñ</a></li>\n<li><a href="/refund">Ð£ÑÐ»Ð¾Ð²Ð¸Ñ Ð²Ð¾Ð·Ð²ÑÐ°ÑÐ°</a></li>\n<li><a href="/support">ÐÐ¾Ð´Ð´ÐµÑÐ¶ÐºÐ°</a></li>\n<li><a href="/status">Ð¡Ð¾ÑÑÐ¾ÑÐ½Ð¸Ðµ ÑÐµÑÐ²ÐµÑÐ¾Ð²</a></li>\n</ul></div>\n<small>Ð ÐµÐ´Ð°ÐºÑÐ¸Ñ Ð¾Ñ 4 Ð´ÐµÐºÐ°Ð±ÑÑ 2026 Ð³.</small>'),
}

DOC_CSS = '<style>\n:root{--bg:#0f1115;--fg:#e8eaed;--mut:#9aa0a6;--acc:#4f8cff;--card:#171a21}\n*{box-sizing:border-box}\nbody{margin:0;background:var(--bg);color:var(--fg);font:16px/1.6 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif}\n.wrap{max-width:680px;margin:0 auto;padding:28px 20px 64px}\nh1{font-size:25px;margin:0 0 6px}.lead{color:var(--mut);margin:0 0 22px}\n.card{background:var(--card);border:1px solid #232733;border-radius:14px;padding:18px;margin:0 0 14px}\n.card h2{font-size:17px;margin:0 0 8px}\n.card p{margin:0 0 10px;color:#c6cad1;font-size:15px}\n.card ul,.card ol{margin:6px 0;padding-left:20px;color:#c6cad1;font-size:15px}\n.card li{margin:4px 0}\na{color:var(--acc)}.btn{display:block;text-align:center;background:var(--acc);color:#fff;text-decoration:none;padding:13px;border-radius:11px;margin:12px 0 0;font-weight:600}\nsmall{color:var(--mut)}\n</style>'


def doc_page_html(title, lead, body):
    """ÐÐ´Ð¸Ð½ÑÐ¹ ÑÐ°Ð±Ð»Ð¾Ð½ ÑÑÑÐ°Ð½Ð¸ÑÑ Ð´Ð¾ÐºÑÐ¼ÐµÐ½ÑÐ° (Ð¿Ð¾Ð»Ð¸ÑÐ¸ÐºÐ°, AUP, Ð²Ð¾Ð·Ð²ÑÐ°Ñ, Ð¿Ð¾Ð´Ð´ÐµÑÐ¶ÐºÐ°, ÑÐµÐºÐ²Ð¸Ð·Ð¸ÑÑ)."""
    return ('<!doctype html><html lang="ru"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>' + title + ' â ÐÐ°ÑÐ¸ÑÑÐ½Ð½ÑÐ¹ Ð´Ð¾ÑÑÑÐ¿</title>' + DOC_CSS +
            '</head><body><div class="wrap">'
            '<h1>' + title + '</h1><p class="lead">' + lead + '</p>' + body +
            '<a class="btn" href="https://t.me/zashishchenny_dostup_bot">Ð Ð±Ð¾ÑÑ</a>'
            '</div></body></html>')


OPERATOR_NAME = os.getenv("OPERATOR_NAME", "Ð¡Ð°Ð¼Ð¾Ð·Ð°Ð½ÑÑÑÐ¹ Ð¸ÑÐ¿Ð¾Ð»Ð½Ð¸ÑÐµÐ»Ñ")
OPERATOR_INN = os.getenv("OPERATOR_INN", "ÑÐºÐ°Ð·Ð°Ð½ Ð² Ð±Ð¾ÑÐµ")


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
<title>ÐÐ¾Ð´ÐºÐ»ÑÑÐµÐ½Ð¸Ðµ Ð² Ð¾Ð´Ð½Ð¾ Ð½Ð°Ð¶Ð°ÑÐ¸Ðµ â ÐÐ°ÑÐ¸ÑÑÐ½Ð½ÑÐ¹ Ð´Ð¾ÑÑÑÐ¿</title>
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
<h1>Ð¡Ð½Ð°ÑÐ°Ð»Ð° Ð¿ÑÐ¸Ð»Ð¾Ð¶ÐµÐ½Ð¸Ðµ â Ð¿Ð¾ÑÐ¾Ð¼ Ð¸Ð½ÑÐµÑÐ½ÐµÑ</h1>
<p class="lead">Ð£ÑÑÐ°Ð½Ð¾Ð²Ð¸ÑÐµ Ð¾ÑÐ´ÐµÐ»ÑÐ½ÑÐ¹ VPN-ÐºÐ»Ð¸ÐµÐ½Ñ, Ð¸Ð¼Ð¿Ð¾ÑÑÐ¸ÑÑÐ¹ÑÐµ Ð¿Ð¾Ð´Ð¿Ð¸ÑÐºÑ Ð¸ Ð²ÐºÐ»ÑÑÐ¸ÑÐµ Ð·Ð°ÑÐ¸ÑÑÐ½Ð½Ð¾Ðµ Ð¿Ð¾Ð´ÐºÐ»ÑÑÐµÐ½Ð¸Ðµ. Ð¢ÑÐ°ÑÐ¸Ðº Ð¿ÑÐ¸Ð»Ð¾Ð¶ÐµÐ½Ð¸Ð¹ Ð¿Ð¾Ð¹Ð´ÑÑ ÑÐµÑÐµÐ· ÑÐµÑÐ²ÐµÑÑ ÑÐµÑÐ²Ð¸ÑÐ°.</p>

<div class="card" id="own-android">
<h2>1. Android: Ð½Ð°Ñ ÐºÐ»Ð¸ÐµÐ½Ñ</h2>
<p>Ð Ð½ÑÐ¼ ÑÐ¶Ðµ Ð²ÑÑÑÐ¾ÐµÐ½Ñ Ð°Ð²ÑÐ¾Ð¼Ð°ÑÐ¸ÑÐµÑÐºÐ°Ñ Ð¿ÑÐ¾Ð²ÐµÑÐºÐ° Ð¸ Ð²ÑÐ±Ð¾Ñ ÑÐ°Ð±Ð¾ÑÐµÐ³Ð¾ Ð¼Ð°ÑÑÑÑÑÐ°. ÐÐ¸ÑÐµÐ³Ð¾ Ð¸Ð¼Ð¿Ð¾ÑÑÐ¸ÑÐ¾Ð²Ð°ÑÑ Ð²ÑÑÑÐ½ÑÑ Ð½Ðµ Ð½ÑÐ¶Ð½Ð¾.</p>
<a class="btn ok" href="/download">Ð¡ÐºÐ°ÑÐ°ÑÑ Â«ÐÐ°ÑÐ¸ÑÑÐ½Ð½ÑÐ¹ Ð´Ð¾ÑÑÑÐ¿Â» 1.0.9</a>
</div>
<div class="card">
<h2>ÐÑÑÐ³Ð¸Ðµ ÑÑÑÑÐ¾Ð¹ÑÑÐ²Ð°</h2>
<p>ÐÐ»Ñ iPhone Ð¸ ÑÐµÐ·ÐµÑÐ²Ð½Ð¾Ð³Ð¾ Ð¿Ð¾Ð´ÐºÐ»ÑÑÐµÐ½Ð¸Ñ Ð²ÑÐ±ÐµÑÐ¸ÑÐµ ÑÐ¾Ð²Ð¼ÐµÑÑÐ¸Ð¼ÑÐ¹ ÐºÐ»Ð¸ÐµÐ½Ñ:</p>
<div id="stores"></div>
</div>

<div class="card">
<h2>2. ÐÐ¼Ð¿Ð¾ÑÑÐ¸ÑÑÐ¹ÑÐµ Ð¿Ð¾Ð´Ð¿Ð¸ÑÐºÑ</h2>
<p>ÐÐ¾Ð´Ð¿Ð¸ÑÐºÐ° Ð¾ÑÐºÑÐ¾ÐµÑÑÑ Ð² Ð¿ÑÐ¸Ð»Ð¾Ð¶ÐµÐ½Ð¸Ð¸ ÑÐ¶Ðµ Ñ Ð½Ð°ÑÐ¸Ð¼ ÑÐµÑÐ²ÐµÑÐ¾Ð¼. ÐÑÑÐ°Ð½ÐµÑÑÑ Ð¿Ð¾Ð´ÑÐ²ÐµÑÐ´Ð¸ÑÑ Ð¿Ð¾Ð´ÐºÐ»ÑÑÐµÐ½Ð¸Ðµ.</p>
<a class="btn ok" id="tap" href="#">ÐÐ¾Ð´ÐºÐ»ÑÑÐ¸ÑÑ</a>
<a class="btn ghost" id="alt" href="#">ÐÑÑÐ³Ð¾Ð¹ ÐºÐ»Ð¸ÐµÐ½Ñ / Ð²ÑÑÐ°Ð²Ð¸ÑÑ Ð²ÑÑÑÐ½ÑÑ</a>
<p class="note" id="hint"></p>
</div>

<div class="card">
<h2>ÐÑÐ»Ð¸ Ð½Ð¸ÑÐµÐ³Ð¾ Ð½Ðµ Ð¾ÑÐºÑÑÐ»Ð¾ÑÑ</h2>
<p>Ð¡ÐºÐ¾Ð¿Ð¸ÑÑÐ¹ÑÐµ Ð¿ÑÑÐ¼ÑÑ ÑÑÑÐ»ÐºÑ Ð¸ Ð²ÑÑÐ°Ð²ÑÑÐµ Ð² ÐºÐ»Ð¸ÐµÐ½Ñ Ð² ÑÐ°Ð·Ð´ÐµÐ»Ðµ &laquo;ÐÐ¾Ð´Ð¿Ð¸ÑÐºÐ¸&raquo; &rarr; &laquo;+&raquo; &rarr; &laquo;ÐÐ¾ ÑÑÑÐ»ÐºÐµ&raquo;:</p>
<code id="sub"></code>
<p style="margin-top:12px" class="note">Ð¡ÑÑÐ»ÐºÐ° ÑÐ°Ð±Ð¾ÑÐ°ÐµÑ Ð¸ Ð±ÐµÐ· Telegram &mdash; ÑÑÐ¾ Ð¾Ð±ÑÑÐ½ÑÐ¹ HTTPS-Ð°Ð´ÑÐµÑ.</p>
</div>

<div class="card">
<h2>ÐÐ¾ÑÑÐ´Ð¾Ðº Ð´ÐµÐ¹ÑÑÐ²Ð¸Ð¹</h2>
<ol class="steps">
<li>ÐÐºÐ»ÑÑÐ¸ÑÐµ VPN Ð² Ð¿ÑÐ¸Ð»Ð¾Ð¶ÐµÐ½Ð¸Ð¸ Ð¸ Ð´Ð¾Ð¶Ð´Ð¸ÑÐµÑÑ ÑÐ¾ÐµÐ´Ð¸Ð½ÐµÐ½Ð¸Ñ.</li>
<li>Ð¢Ð¾Ð»ÑÐºÐ¾ Ð¿Ð¾ÑÐ»Ðµ ÑÑÐ¾Ð³Ð¾ Ð¾ÑÐºÑÑÐ²Ð°Ð¹ÑÐµ Telegram &mdash; ÑÐ°Ðº ÑÐ½Ð¸Ð¼Ð°ÐµÑÑÑ &laquo;Ð·Ð°Ð¼ÐºÐ½ÑÑÑÐ¹ ÐºÑÑÐ³&raquo;, ÐºÐ¾Ð³Ð´Ð° Ð±ÐµÐ· VPN Telegram Ð½Ðµ Ð³ÑÑÐ·Ð¸ÑÑÑ.</li>
<li>Ð Ð¿Ð¾Ð´Ð¿Ð¸ÑÐºÐµ ÐµÑÑÑ ÑÐ°Ð·Ð½ÑÐµ ÑÐµÑÐ²ÐµÑÑ, Ð¿Ð¾ÑÑÑ Ð¸ Ð¿ÑÐ¾ÑÐ¾ÐºÐ¾Ð»Ñ. ÐÑÐ»Ð¸ Ð¾Ð´Ð¸Ð½ Ð¼Ð°ÑÑÑÑÑ Ð¾Ð³ÑÐ°Ð½Ð¸ÑÐµÐ½ ÑÐµÑÑÑ, Ð²ÑÐ±ÐµÑÐ¸ÑÐµ ÑÐ»ÐµÐ´ÑÑÑÐ¸Ð¹ Ð´Ð¾ÑÑÑÐ¿Ð½ÑÐ¹ Ð² ÐºÐ»Ð¸ÐµÐ½ÑÐµ.</li>
</ol>
<hr>
<p class="note">Ð¡Ð¾ÑÑÐ¾ÑÐ½Ð¸Ðµ ÑÐµÑÐ²ÐµÑÐ¾Ð² Ð¸ Ð·Ð°Ð´ÐµÑÐ¶ÐºÑ Ð¼Ð¾Ð¶Ð½Ð¾ Ð¿ÑÐ¾Ð²ÐµÑÐ¸ÑÑ ÐºÐ¾Ð¼Ð°Ð½Ð´Ð¾Ð¹ /status Ð² Ð±Ð¾ÑÐµ. ÐÐ¿Ð»Ð°ÑÐ° &mdash; Telegram Stars, Ð±ÐµÐ· Ð±Ð°Ð½ÐºÐ¾Ð²ÑÐºÐ¸Ñ ÐºÐ°ÑÑ.</p>
</div>

<script>
var SUB=SUBURL;
var UA=navigator.userAgent.toLowerCase();
var isIOS=/iphone|ipad|ipod/.test(UA)||(/macintosh/.test(UA)&&navigator.maxTouchPoints>1);
var isAndroid=/android/.test(UA);
var enc=encodeURIComponent;
var links=[
 {n:"v2rayNG",p:"android",scheme:"v2rayng://install-sub/?url="+enc(SUB)+"%23"+enc("ÐÐ°ÑÐ¸ÑÑÐ½Ð½ÑÐ¹ Ð´Ð¾ÑÑÑÐ¿"),store:"https://github.com/2dust/v2rayNG/releases"},
 {n:"Happ",p:"android",scheme:"happ://add/"+SUB,store:"https://github.com/happ-proxy/happ-android/releases"},
 {n:"Karing",p:"android",scheme:"karing://import-config?url="+enc(SUB)+"%23"+enc("ÐÐ°ÑÐ¸ÑÑÐ½Ð½ÑÐ¹ Ð´Ð¾ÑÑÑÐ¿"),store:"https://play.google.com/store/apps/details?id=me.zhanghai.android.files"},
 {n:"Hiddify",p:"android",scheme:"hiddify://import/"+enc(SUB)+"%23"+enc("ÐÐ°ÑÐ¸ÑÑÐ½Ð½ÑÐ¹ Ð´Ð¾ÑÑÑÐ¿"),store:"https://play.google.com/store/apps/details?id=ir.towera.marzban"},
 {n:"NekoBox",p:"android",scheme:"sn://subscription?url="+enc(SUB)+"&name="+enc("ÐÐ°ÑÐ¸ÑÑÐ½Ð½ÑÐ¹ Ð´Ð¾ÑÑÑÐ¿"),store:""},
 {n:"sing-box",p:"android",scheme:"sing-box://import-remote-profile?url="+enc(SUB)+"%23"+enc("ÐÐ°ÑÐ¸ÑÑÐ½Ð½ÑÐ¹ Ð´Ð¾ÑÑÑÐ¿"),store:""},
 {n:"Streisand",p:"ios",scheme:"streisand://import/"+enc(SUB)+"%23"+enc("ÐÐ°ÑÐ¸ÑÑÐ½Ð½ÑÐ¹ Ð´Ð¾ÑÑÑÐ¿"),store:"https://apps.apple.com/app/streisand/id6458534992"},
 {n:"V2Box",p:"ios",scheme:"v2box://install-sub?url="+enc(SUB)+"&name="+enc("ÐÐ°ÑÐ¸ÑÑÐ½Ð½ÑÐ¹ Ð´Ð¾ÑÑÑÐ¿")+"&lock=true",store:"https://apps.apple.com/app/v2box/id1585116522"},
 {n:"Happ",p:"ios",scheme:"happ://add/"+SUB,store:"https://apps.apple.com/app/happ/id1446620672"},
 {n:"sing-box",p:"ios",scheme:"sing-box://import-remote-profile?url="+enc(SUB)+"%23"+enc("ÐÐ°ÑÐ¸ÑÑÐ½Ð½ÑÐ¹ Ð´Ð¾ÑÑÑÐ¿"),store:""},
 {n:"Karing",p:"ios",scheme:"karing://import-config?url="+enc(SUB)+"%23"+enc("ÐÐ°ÑÐ¸ÑÑÐ½Ð½ÑÐ¹ Ð´Ð¾ÑÑÑÐ¿"),store:"https://apps.apple.com/app/karing/id1467744283"}
];
var pref=isIOS?"ios":(isAndroid?"android":"");
var cands=links.filter(function(x){return x.p===pref;});
if(!cands.length)cands=links.filter(function(x){return x.p==="ios";});
var primary=cands[0];
var others=links.filter(function(x){return x!==primary;});
var tap=document.getElementById("tap");
tap.href=primary.scheme;
tap.textContent="ÐÐ¾Ð´ÐºÐ»ÑÑÐ¸ÑÑ Ð² "+primary.n;
document.getElementById("hint").textContent=isIOS?"ÐÐ° iPhone Ð¾ÑÐºÑÐ¾ÐµÑÑÑ Ð¿ÑÐ¸Ð»Ð¾Ð¶ÐµÐ½Ð¸Ðµ Ð¸ ÑÐ¿ÑÐ¾ÑÐ¸Ñ Ð¿Ð¾Ð´ÑÐ²ÐµÑÐ¶Ð´ÐµÐ½Ð¸Ðµ.":(isAndroid?"ÐÐ° Android Ð¾ÑÐºÑÐ¾ÐµÑÑÑ Ð¿ÑÐ¸Ð»Ð¾Ð¶ÐµÐ½Ð¸Ðµ Ñ Ð³Ð¾ÑÐ¾Ð²Ð¾Ð¹ Ð¿Ð¾Ð´Ð¿Ð¸ÑÐºÐ¾Ð¹.":"ÐÑÐºÑÐ¾ÐµÑÑÑ Ð¿ÑÐ¸Ð»Ð¾Ð¶ÐµÐ½Ð¸Ðµ Ð¿Ð¾ ÑÐ¼Ð¾Ð»ÑÐ°Ð½Ð¸Ñ.");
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
document.getElementById("hint").textContent+=" ÐÑÐ»Ð¸ ÑÑÑÐ°Ð½Ð¸ÑÐ° Ð¿Ð¾ÐºÐ°Ð¶ÐµÑ Â«Ð¤Ð°Ð¹Ð» Ð½Ðµ Ð½Ð°Ð¹Ð´ÐµÐ½Â» â ÐºÐ»Ð¸ÐµÐ½Ñ Ð½Ðµ ÑÑÑÐ°Ð½Ð¾Ð²Ð»ÐµÐ½: ÑÐºÐ°ÑÐ°Ð¹ÑÐµ ÐµÐ³Ð¾ ÐºÐ½Ð¾Ð¿ÐºÐ¾Ð¹ Ð²ÑÑÐµ, Ð¿Ð¾ÑÐ¾Ð¼ Ð½Ð°Ð¶Ð¼Ð¸ÑÐµ Â«ÐÐ¾Ð´ÐºÐ»ÑÑÐ¸ÑÑÂ» ÐµÑÑ ÑÐ°Ð·.";
document.getElementById("sub").textContent=SUB;
</script>
</div></body></html>"""


async def open_client(request):
    """Ð¡ÑÑÐ°Ð½Ð¸ÑÐ°-Ð¾Ð±ÑÑÐ² Ð·Ð°Ð¼ÐºÐ½ÑÑÐ¾Ð³Ð¾ ÐºÑÑÐ³Ð°: Ð¿Ð¾Ð´ÐºÐ»ÑÑÐ¸ÑÑÑÑ Ðº VPN Ð±ÐµÐ· Telegram.

    ÐÐµÐ· VPN Ð½Ðµ Ð·Ð°Ð¹ÑÐ¸ Ð² Telegram -> Ð·Ð½Ð°ÑÐ¸Ñ ÐºÐ¾Ð½ÑÐ¸Ð³ Ð´Ð¾Ð»Ð¶ÐµÐ½ Ð¾ÑÐ´Ð°Ð²Ð°ÑÑÑÑ Ð¿Ð¾ Ð¾Ð±ÑÑÐ½Ð¾Ð¹
    HTTPS-ÑÑÑÐ»ÐºÐµ, Ð° Ð½Ðµ Ð¸Ð·-Ð¿Ð¾Ð´ Telegram. ÐÐ´ÐµÑÑ â ÐºÐ½Ð¾Ð¿ÐºÐ¸ Ð¸Ð¼Ð¿Ð¾ÑÑÐ° Ð² ÐºÐ»Ð¸ÐµÐ½Ñ.
    """
    uid = request.query.get("uid", "").strip()
    url = request.query.get("url", "").strip()
    if not uid:
        uid = request.query.get("uuid", "").strip()
    if not url:
        url = request.query.get("sub", "").strip()
    if not url:
        # Ð¿Ð¾Ð´Ð¿Ð¸ÑÐºÑ Ð²Ð¾ÑÑÑÐ°Ð½Ð°Ð²Ð»Ð¸Ð²Ð°ÐµÐ¼ Ð¿Ð¾ uid Ð¸Ð· ÐÐ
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
<title>ÐÑÐµÑÑÐ° Ð¸ Ð¿ÑÐ°Ð²Ð¸Ð»Ð° â ÐÐ°ÑÐ¸ÑÑÐ½Ð½ÑÐ¹ Ð´Ð¾ÑÑÑÐ¿</title>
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
<h1>ÐÑÐµÑÑÐ° Ð¸ Ð¿ÑÐ°Ð²Ð¸Ð»Ð° Ð¸ÑÐ¿Ð¾Ð»ÑÐ·Ð¾Ð²Ð°Ð½Ð¸Ñ</h1>
<p class="lead">Ð¡ÐµÑÐ²Ð¸Ñ Â«ÐÐ°ÑÐ¸ÑÑÐ½Ð½ÑÐ¹ Ð´Ð¾ÑÑÑÐ¿Â» Â· Telegram-Ð±Ð¾Ñ @zashishchenny_dostup_bot</p>

<div class="card"><h2>1. ÐÑÐµÐ´Ð¼ÐµÑ</h2>
<p>ÐÑÐ¿Ð¾Ð»Ð½Ð¸ÑÐµÐ»Ñ Ð¿ÑÐµÐ´Ð¾ÑÑÐ°Ð²Ð»ÑÐµÑ Ð´Ð¾ÑÑÑÐ¿ Ðº ÑÐµÑÐ²Ð¸ÑÑ ÑÐ´Ð°Ð»ÑÐ½Ð½Ð¾Ð³Ð¾ Ð´Ð¾ÑÑÑÐ¿Ð° (VPN) ÑÐµÑÐµÐ· ÑÐµÑÑ, Ð° ÐÐ°ÐºÐ°Ð·ÑÐ¸Ðº Ð¾Ð¿Ð»Ð°ÑÐ¸Ð²Ð°ÐµÑ Ð¿Ð¾Ð´Ð¿Ð¸ÑÐºÑ. Ð£ÑÐ»ÑÐ³Ð° Ð¾ÐºÐ°Ð·ÑÐ²Ð°ÐµÑÑÑ Ð² Ð²Ð¸Ð´Ðµ ÑÐµÑÐ½Ð¸ÑÐµÑÐºÐ¾Ð¹ Ð²Ð¾Ð·Ð¼Ð¾Ð¶Ð½Ð¾ÑÑÐ¸ ÑÐ¸ÑÑÐ¾Ð²Ð°Ð½Ð½Ð¾Ð³Ð¾ Ð¿Ð¾Ð´ÐºÐ»ÑÑÐµÐ½Ð¸Ñ Ðº ÑÐµÑÐ²ÐµÑÐ°Ð¼ ÐÑÐ¿Ð¾Ð»Ð½Ð¸ÑÐµÐ»Ñ.</p></div>

<div class="card"><h2>2. Ð¡ÑÐ¾Ð¸Ð¼Ð¾ÑÑÑ Ð¸ Ð¾Ð¿Ð»Ð°ÑÐ°</h2>
<p>ÐÐ¿Ð»Ð°ÑÐ° Ð¿ÑÐ¾Ð¸Ð·Ð²Ð¾Ð´Ð¸ÑÑÑ Ð²Ð½ÑÑÑÐµÐ½Ð½ÐµÐ¹ Ð²Ð°Ð»ÑÑÐ¾Ð¹ Telegram (Stars) Ð·Ð° Ð¿ÐµÑÐ¸Ð¾Ð´ Ð¿Ð¾Ð´Ð¿Ð¸ÑÐºÐ¸. ÐÐ¿Ð»Ð°ÑÐ° Ð¿ÐµÑÐµÑÐ¸ÑÐ»ÑÐµÑÑÑ Ð½Ð° ÑÑÑÑ ÐÑÐ¿Ð¾Ð»Ð½Ð¸ÑÐµÐ»Ñ Ð² ÑÐµÐ¶Ð¸Ð¼Ðµ ÐÐÐ (Ð½Ð°Ð»Ð¾Ð³ Ð½Ð° Ð¿ÑÐ¾ÑÐµÑÑÐ¸Ð¾Ð½Ð°Ð»ÑÐ½ÑÐ¹ Ð´Ð¾ÑÐ¾Ð´). Ð¡ÑÐ¾Ð¸Ð¼Ð¾ÑÑÑ ÑÐºÐ°Ð·Ð°Ð½Ð° Ð² Ð±Ð¾ÑÐµ. ÐÐ²ÑÐ¾Ð¼Ð°ÑÐ¸ÑÐµÑÐºÐ¾Ðµ Ð¿ÑÐ¾Ð´Ð»ÐµÐ½Ð¸Ðµ Ð½Ðµ Ð¿ÑÐ¾Ð¸Ð·Ð²Ð¾Ð´Ð¸ÑÑÑ: Ð¿Ð¾Ð´Ð¿Ð¸ÑÐºÐ° Ð¿ÑÐ¾Ð´Ð»ÐµÐ²Ð°ÐµÑÑÑ ÑÐ¾Ð»ÑÐºÐ¾ Ð¿Ð¾ Ð½Ð¾Ð²Ð¾Ð¹ Ð¾Ð¿Ð»Ð°ÑÐµ.</p></div>

<div class="card"><h2>3. Ð§ÑÐ¾ Ð´Ð°ÑÑ Ð¿Ð¾Ð´Ð¿Ð¸ÑÐºÐ°</h2>
<ul>
<li>ÐÐµÑÑÐ¾Ð½Ð°Ð»ÑÐ½ÑÐ¹ Ð´Ð¾ÑÑÑÐ¿ Ðº ÑÐµÑÐ²ÐµÑÐ°Ð¼ ÐÑÐ¿Ð¾Ð»Ð½Ð¸ÑÐµÐ»Ñ Ð½Ð° ÑÑÐ¾Ðº Ð¾Ð¿Ð»Ð°ÑÐµÐ½Ð½Ð¾Ð¹ Ð¿Ð¾Ð´Ð¿Ð¸ÑÐºÐ¸.</li>
<li>ÐÐ´Ð¸Ð½ Ð°ÐºÑÐ¸Ð²Ð½ÑÐ¹ ÐºÐ»Ð¸ÐµÐ½Ñ (Ð¾Ð´Ð½Ð¾ ÑÑÑÑÐ¾Ð¹ÑÑÐ²Ð¾ Ð¸Ð»Ð¸ Ð¿ÑÐ¾ÑÐ¸Ð»Ñ) Ð½Ð° Ð¿ÐµÑÐ¸Ð¾Ð´ Ð¿Ð¾Ð´Ð¿Ð¸ÑÐºÐ¸.</li>
<li>ÐÐµÑÐ¿Ð»Ð°ÑÐ½ÑÐ¹ Ð¿ÑÐ¾Ð±Ð½ÑÐ¹ Ð¿ÐµÑÐ¸Ð¾Ð´ (ÑÑÐ¸Ð°Ð») â Ð¾Ð´Ð¸Ð½ ÑÐ°Ð·, ÑÑÐ¾Ðº Ð¸ Ð¾Ð±ÑÑÐ¼ ÑÐºÐ°Ð·Ð°Ð½Ñ Ð² Ð±Ð¾ÑÐµ.</li>
</ul></div>

<div class="card"><h2>4. ÐÐ±ÑÐ·Ð°Ð½Ð½Ð¾ÑÑÐ¸ ÐÐ°ÐºÐ°Ð·ÑÐ¸ÐºÐ°</h2>
<ul>
<li>ÐÐµ Ð¸ÑÐ¿Ð¾Ð»ÑÐ·Ð¾Ð²Ð°ÑÑ ÑÐµÑÐ²Ð¸Ñ Ð´Ð»Ñ Ð¿ÑÐ¾ÑÐ¸Ð²Ð¾Ð¿ÑÐ°Ð²Ð½ÑÑ Ð´ÐµÐ¹ÑÑÐ²Ð¸Ð¹ Ð¸ Ð´Ð»Ñ ÑÐ°ÑÐ¿ÑÐ¾ÑÑÑÐ°Ð½ÐµÐ½Ð¸Ñ Ð·Ð°Ð¿ÑÐµÑÑÐ½Ð½Ð¾Ð³Ð¾ ÐºÐ¾Ð½ÑÐµÐ½ÑÐ°.</li>
<li>ÐÐµ Ð¿ÐµÑÐµÐ´Ð°Ð²Ð°ÑÑ ÑÑÑÑÐ½ÑÐµ Ð´Ð°Ð½Ð½ÑÐµ Ð¸ ÑÑÑÐ»ÐºÐ¸-Ð¿Ð¾Ð´Ð¿Ð¸ÑÐºÐ¸ ÑÑÐµÑÑÐ¸Ð¼ Ð»Ð¸ÑÐ°Ð¼.</li>
<li>ÐÐµ Ð¿ÑÐµÐ´Ð¿ÑÐ¸Ð½Ð¸Ð¼Ð°ÑÑ Ð´ÐµÐ¹ÑÑÐ²Ð¸Ð¹ Ð¿Ð¾ Ð´ÐµÐ°Ð½Ð¾Ð½Ð¸Ð¼Ð¸Ð·Ð°ÑÐ¸Ð¸, ÑÐºÐ°Ð½Ð¸ÑÐ¾Ð²Ð°Ð½Ð¸Ñ Ð¸ Ð½Ð°Ð³ÑÑÐ·ÐºÐµ Ð½Ð° ÑÐµÑÐ²ÐµÑÑ ÑÐ²ÐµÑÑ Ð¾Ð±ÑÑÐ½Ð¾Ð³Ð¾ Ð¸ÑÐ¿Ð¾Ð»ÑÐ·Ð¾Ð²Ð°Ð½Ð¸Ñ.</li>
<li>ÐÐ±ÐµÑÐ¿ÐµÑÐ¸ÑÑ ÑÐ¾Ð±ÑÑÐ²ÐµÐ½Ð½ÑÑ Ð±ÐµÐ·Ð¾Ð¿Ð°ÑÐ½Ð¾ÑÑÑ ÑÑÑÑÐ¾Ð¹ÑÑÐ²Ð° Ð¸ Ð½Ðµ Ð¿ÑÐ±Ð»Ð¸ÐºÐ¾Ð²Ð°ÑÑ Ð¿ÐµÑÑÐ¾Ð½Ð°Ð»ÑÐ½ÑÐµ Ð´Ð°Ð½Ð½ÑÐµ Ð¿ÑÐ¸ Ð¾Ð±ÑÐ°ÑÐµÐ½Ð¸Ð¸ Ð² Ð¿Ð¾Ð´Ð´ÐµÑÐ¶ÐºÑ.</li>
</ul></div>

<div class="card"><h2>5. ÐÐ¾Ð·Ð²ÑÐ°Ñ</h2>
<p>ÐÑÐ»Ð¸ Ð¿Ð¾Ð´ÐºÐ»ÑÑÐµÐ½Ð¸Ðµ ÑÐµÑÐ½Ð¸ÑÐµÑÐºÐ¸ Ð½ÐµÐ²Ð¾Ð·Ð¼Ð¾Ð¶Ð½Ð¾ Ð¿Ð¾ Ð¿ÑÐ¸ÑÐ¸Ð½Ð°Ð¼ Ð½Ð° ÑÑÐ¾ÑÐ¾Ð½Ðµ ÐÑÐ¿Ð¾Ð»Ð½Ð¸ÑÐµÐ»Ñ, ÐÐ°ÐºÐ°Ð·ÑÐ¸Ðº Ð²Ð¿ÑÐ°Ð²Ðµ Ð·Ð°Ð¿ÑÐ¾ÑÐ¸ÑÑ Ð²Ð¾Ð·Ð²ÑÐ°Ñ Ð½ÐµÐ¸ÑÐ¿Ð¾Ð»ÑÐ·Ð¾Ð²Ð°Ð½Ð½Ð¾Ð³Ð¾ Ð¿ÐµÑÐ¸Ð¾Ð´Ð° Ð¿ÑÐ¾Ð¿Ð¾ÑÑÐ¸Ð¾Ð½Ð°Ð»ÑÐ½Ð¾. ÐÐ±ÑÐ°ÑÐµÐ½Ð¸Ñ Ð¿ÑÐ¸Ð½Ð¸Ð¼Ð°ÑÑÑÑ Ð² Ð±Ð¾ÑÐµ Ð² ÑÐ°Ð·Ð´ÐµÐ»Ðµ Ð¿Ð¾Ð´Ð´ÐµÑÐ¶ÐºÐ¸ Ð² ÑÐµÑÐµÐ½Ð¸Ðµ 24 ÑÐ°ÑÐ¾Ð² Ñ Ð¼Ð¾Ð¼ÐµÐ½ÑÐ° Ð¾Ð±Ð½Ð°ÑÑÐ¶ÐµÐ½Ð¸Ñ Ð½ÐµÐ¸ÑÐ¿ÑÐ°Ð²Ð½Ð¾ÑÑÐ¸. ÐÐ¾Ð·Ð²ÑÐ°ÑÑ Stars Ð¾ÑÐ¾ÑÐ¼Ð»ÑÑÑÑÑ ÑÐµÑÐµÐ· Telegram Fragment.</p></div>

<div class="card"><h2>6. ÐÐ³ÑÐ°Ð½Ð¸ÑÐµÐ½Ð¸Ðµ Ð¾ÑÐ²ÐµÑÑÑÐ²ÐµÐ½Ð½Ð¾ÑÑÐ¸</h2>
<p>ÐÑÐ¿Ð¾Ð»Ð½Ð¸ÑÐµÐ»Ñ Ð½Ðµ Ð³Ð°ÑÐ°Ð½ÑÐ¸ÑÑÐµÑ Ð±ÐµÑÐ¿ÐµÑÐµÐ±Ð¾Ð¹Ð½Ð¾Ð¹ ÑÐ°Ð±Ð¾ÑÑ ÑÐµÑÐ²Ð¸ÑÐ°, Ð²ÐºÐ»ÑÑÐ°Ñ Ð¿ÐµÑÐµÐ±Ð¾Ð¸ Ñ ÑÐ¾ÑÑÐ¸Ð½Ð³-Ð¿ÑÐ¾Ð²Ð°Ð¹Ð´ÐµÑÐ°, Ð¸Ð·Ð¼ÐµÐ½ÐµÐ½Ð¸Ñ ÑÐµÑÐµÐ²Ð¾Ð¹ Ð¸Ð½ÑÑÐ°ÑÑÑÑÐºÑÑÑÑ Ð¸ Ð¾Ð³ÑÐ°Ð½Ð¸ÑÐµÐ½Ð¸Ñ Ð½Ð° ÑÑÐ¾ÑÐ¾Ð½Ðµ ÐÐ°ÐºÐ°Ð·ÑÐ¸ÐºÐ°. ÐÑÐ¿Ð¾Ð»Ð½Ð¸ÑÐµÐ»Ñ Ð½Ðµ Ð¾ÑÐ²ÐµÑÐ°ÐµÑ Ð·Ð° ÑÐ±ÑÑÐºÐ¸, Ð²Ð¾Ð·Ð½Ð¸ÐºÑÐ¸Ðµ Ð¸Ð·-Ð·Ð° Ð¸ÑÐ¿Ð¾Ð»ÑÐ·Ð¾Ð²Ð°Ð½Ð¸Ñ Ð¸Ð»Ð¸ Ð½ÐµÐ²Ð¾Ð·Ð¼Ð¾Ð¶Ð½Ð¾ÑÑÐ¸ Ð¸ÑÐ¿Ð¾Ð»ÑÐ·Ð¾Ð²Ð°Ð½Ð¸Ñ ÑÐµÑÐ²Ð¸ÑÐ°.</p></div>

<div class="card"><h2>7. ÐÐ°Ð½Ð½ÑÐµ</h2>
<p>ÐÐ¾Ñ ÑÑÐ°Ð½Ð¸Ñ: Telegram ID, Ð¸Ð´ÐµÐ½ÑÐ¸ÑÐ¸ÐºÐ°ÑÐ¾Ñ Ð¿Ð¾Ð´ÐºÐ»ÑÑÐµÐ½Ð¸Ñ, Ð´Ð°ÑÑ Ð½Ð°ÑÐ°Ð»Ð° Ð¸ Ð¾ÐºÐ¾Ð½ÑÐ°Ð½Ð¸Ñ Ð¿Ð¾Ð´Ð¿Ð¸ÑÐºÐ¸, ÑÑÐ¼Ð¼Ñ Ð¾Ð¿Ð»Ð°Ñ, ÑÐµÑÐµÑÐ°Ð»ÑÐ½ÑÐ¹ ÐºÐ¾Ð´. Ð­ÑÐ¸ Ð´Ð°Ð½Ð½ÑÐµ Ð½Ðµ Ð¿ÐµÑÐµÐ´Ð°ÑÑÑÑ ÑÑÐµÑÑÐ¸Ð¼ Ð»Ð¸ÑÐ°Ð¼, ÐºÑÐ¾Ð¼Ðµ ÑÐ»ÑÑÐ°ÐµÐ², Ð¿ÑÐµÐ´ÑÑÐ¼Ð¾ÑÑÐµÐ½Ð½ÑÑ Ð·Ð°ÐºÐ¾Ð½Ð¾Ð¼, Ð¸ Ð½Ðµ Ð¸ÑÐ¿Ð¾Ð»ÑÐ·ÑÑÑÑÑ Ð´Ð»Ñ ÑÐ°ÑÑÑÐ»Ð¾Ðº. ÐÐ¾Ð´Ð¿Ð¸ÑÐºÑ Ð¼Ð¾Ð¶Ð½Ð¾ ÑÐ´Ð°Ð»Ð¸ÑÑ ÐºÐ¾Ð¼Ð°Ð½Ð´Ð¾Ð¹ Ð² Ð¿Ð¾Ð´Ð´ÐµÑÐ¶ÐºÐµ.</p></div>

<div class="card"><h2>8. ÐÐ·Ð¼ÐµÐ½ÐµÐ½Ð¸Ðµ ÑÑÐ»Ð¾Ð²Ð¸Ð¹</h2>
<p>ÐÑÐ¿Ð¾Ð»Ð½Ð¸ÑÐµÐ»Ñ Ð²Ð¿ÑÐ°Ð²Ðµ Ð¸Ð·Ð¼ÐµÐ½Ð¸ÑÑ ÑÑÐ»Ð¾Ð²Ð¸Ñ. ÐÐ¾Ð²Ð°Ñ ÑÐµÐ´Ð°ÐºÑÐ¸Ñ Ð¿ÑÐ±Ð»Ð¸ÐºÑÐµÑÑÑ Ð¿Ð¾ ÑÑÐ¾Ð¹ ÑÑÑÐ»ÐºÐµ Ð¸ Ð´ÐµÐ¹ÑÑÐ²ÑÐµÑ Ñ Ð¼Ð¾Ð¼ÐµÐ½ÑÐ° Ð¿ÑÐ±Ð»Ð¸ÐºÐ°ÑÐ¸Ð¸. ÐÑÐ¾Ð´Ð¾Ð»Ð¶Ð°Ñ Ð¿Ð¾Ð»ÑÐ·Ð¾Ð²Ð°ÑÑÑÑ ÑÐµÑÐ²Ð¸ÑÐ¾Ð¼, ÐÐ°ÐºÐ°Ð·ÑÐ¸Ðº Ð¿Ð¾Ð´ÑÐ²ÐµÑÐ¶Ð´Ð°ÐµÑ ÑÐ¾Ð³Ð»Ð°ÑÐ¸Ðµ Ñ Ð½Ð¾Ð²Ð¾Ð¹ ÑÐµÐ´Ð°ÐºÑÐ¸ÐµÐ¹.</p></div>

<div class="card"><h2>9. Ð Ð°Ð·ÑÐµÑÐµÐ½Ð¸Ðµ ÑÐ¿Ð¾ÑÐ¾Ð²</h2>
<p>Ð¡Ð¿Ð¾ÑÑ ÑÐµÑÐ°ÑÑÑÑ Ð² Ð´Ð¾ÑÑÐ´ÐµÐ±Ð½Ð¾Ð¼ Ð¿Ð¾ÑÑÐ´ÐºÐµ Ð² Ð¿ÐµÑÐµÐ¿Ð¸ÑÐºÐµ Ñ ÐÑÐ¿Ð¾Ð»Ð½Ð¸ÑÐµÐ»ÐµÐ¼. ÐÑÐ¸Ð¼ÐµÐ½ÑÐµÑÑÑ Ð¿ÑÐ°Ð²Ð¾ Ð Ð¾ÑÑÐ¸Ð¹ÑÐºÐ¾Ð¹ Ð¤ÐµÐ´ÐµÑÐ°ÑÐ¸Ð¸.</p></div>

<a class="btn" href="https://t.me/zashishchenny_dostup_bot">Ð Ð±Ð¾ÑÑ</a>
<div class="card"><h2>10. ÐÐ¾ÐºÑÐ¼ÐµÐ½ÑÑ ÑÐµÑÐ²Ð¸ÑÐ°</h2><ul>
<li><a href="/privacy">ÐÐ¾Ð»Ð¸ÑÐ¸ÐºÐ° Ð¾Ð±ÑÐ°Ð±Ð¾ÑÐºÐ¸ Ð¿ÐµÑÑÐ¾Ð½Ð°Ð»ÑÐ½ÑÑ Ð´Ð°Ð½Ð½ÑÑ</a></li>
<li><a href="/aup">ÐÑÐ°Ð²Ð¸Ð»Ð° Ð´Ð¾Ð¿ÑÑÑÐ¸Ð¼Ð¾Ð³Ð¾ Ð¸ÑÐ¿Ð¾Ð»ÑÐ·Ð¾Ð²Ð°Ð½Ð¸Ñ</a></li>
<li><a href="/refund">Ð£ÑÐ»Ð¾Ð²Ð¸Ñ Ð²Ð¾Ð·Ð²ÑÐ°ÑÐ°</a></li>
<li><a href="/support">ÐÐ¾Ð´Ð´ÐµÑÐ¶ÐºÐ°</a></li>
<li><a href="/reqs">Ð ÐµÐºÐ²Ð¸Ð·Ð¸ÑÑ Ð¸ÑÐ¿Ð¾Ð»Ð½Ð¸ÑÐµÐ»Ñ</a></li>
</ul></div>
<small>Ð ÐµÐ´Ð°ÐºÑÐ¸Ñ Ð¾Ñ 4 Ð´ÐµÐºÐ°Ð±ÑÑ 2026 Ð³. ÐÑÐ¿Ð¾Ð»Ð½Ð¸ÑÐµÐ»Ñ: ÑÐ°Ð¼Ð¾Ð·Ð°Ð½ÑÑÑÐ¹, ÐÐÐ, ÑÐµÐº Ð²ÑÐ´Ð°ÑÑÑÑ Ð¿Ð¾ Ð·Ð°Ð¿ÑÐ¾ÑÑ Ð² Ð¿Ð¾Ð´Ð´ÐµÑÐ¶ÐºÑ.</small>
</div></body></html>"""


MINI_APP_HTML = """<!doctype html>
<html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Ð¢Ð°ÑÐ¸ÑÑ â ÐÐ°ÑÐ¸ÑÑÐ½Ð½ÑÐ¹ Ð´Ð¾ÑÑÑÐ¿</title>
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
<h1>ÐÐ¾ÑÑÑÐ¿</h1>
<p class="lead">ÐÐ¿Ð»Ð°ÑÐ° Telegram Stars. ÐÐ¾Ð´Ð¿Ð¸ÑÐºÐ° Ð½Ð°ÑÐ¸Ð½Ð°ÐµÑÑÑ ÑÑÐ°Ð·Ñ Ð¿Ð¾ÑÐ»Ðµ Ð¾Ð¿Ð»Ð°ÑÑ.</p>
<div class="emergency">
<h2>Ð¡ÑÐ°Ð±Ð¸Ð»ÑÐ½Ð¾Ðµ Ð¿Ð¾Ð´ÐºÐ»ÑÑÐµÐ½Ð¸Ðµ</h2>
<p>ÐÑÐ»Ð¸ Ð¼Ð¾Ð±Ð¸Ð»ÑÐ½Ð°Ñ ÑÐµÑÑ Ð½ÐµÑÑÐ°Ð±Ð¸Ð»ÑÐ½Ð°, ÑÐ½Ð°ÑÐ°Ð»Ð° Ð²ÐºÐ»ÑÑÐ¸ÑÐµ Ð·Ð°ÑÐ¸ÑÑÐ½Ð½Ð¾Ðµ ÑÐ¾ÐµÐ´Ð¸Ð½ÐµÐ½Ð¸Ðµ Ð² VPN-ÐºÐ»Ð¸ÐµÐ½ÑÐµ, Ð·Ð°ÑÐµÐ¼ Ð¾ÑÐºÑÐ¾Ð¹ÑÐµ Telegram. Ð¡ÐµÑÐ²Ð¸Ñ Ð½Ðµ ÑÑÐ¸Ð»Ð¸Ð²Ð°ÐµÑ ÑÐ°Ð´Ð¸Ð¾ÑÐ¸Ð³Ð½Ð°Ð», Ð½Ð¾ Ð°Ð²ÑÐ¾Ð¼Ð°ÑÐ¸ÑÐµÑÐºÐ¸ Ð²ÑÐ´Ð°ÑÑ Ð¾ÑÐ½Ð¾Ð²Ð½Ð¾Ð¹ Ð¸ ÑÐµÐ·ÐµÑÐ²Ð½ÑÐµ Ð¼Ð°ÑÑÑÑÑÑ.</p>
<div class="actions"><a class="btn" href="/download">Ð¡ÐºÐ°ÑÐ°ÑÑ Android</a><a class="btn secondary" href="https://t.me/zashishchenny_dostup_bot?start=device">ÐÑÐ¸Ð²ÑÐ·Ð°ÑÑ ÐºÐ»Ð¸ÐµÐ½Ñ</a></div>
<div class="status" id="node-status">ÐÑÐ¾Ð²ÐµÑÑÑ Ð´Ð¾ÑÑÑÐ¿Ð½Ð¾ÑÑÑ Ð¼Ð°ÑÑÑÑÑÐ¾Ð²â¦</div>
</div>
__PLANS__
<p class="note">Ð¢Ð°ÑÐ¸ÑÑ Ð¿ÑÐ¾Ð´Ð»ÐµÐ²Ð°ÑÑÑÑ Ð½Ð° ÑÑÐ¾Ðº Ð¿Ð¾ÐºÑÐ¿ÐºÐ¸. ÐÐ¾Ð·Ð²ÑÐ°Ñ Stars â 7 Ð´Ð½ÐµÐ¹, ÐµÑÐ»Ð¸ Ð´Ð¾ÑÑÑÐ¿ Ð½Ðµ Ð²ÑÐ´Ð°Ð½.
ÐÑÐµÑÑÐ° Ð¸ Ð¿ÑÐ°Ð²Ð¸Ð»Ð°: <a href="/terms">/terms</a>.</p>
</div><script>
fetch('/api/speed').then(r=>r.json()).then(d=>{const a=(d.nodes||[]).filter(x=>x.ms!==null);document.getElementById('node-status').textContent=a.length?'ÐÐ¾ÑÑÑÐ¿Ð½Ð¾ Ð¼Ð°ÑÑÑÑÑÐ¾Ð²: '+a.length+'. ÐÑÑÑÐ¸Ð¹ ÑÐµÐ¹ÑÐ°Ñ: '+a[0].name+' â '+a[0].ms+' Ð¼Ñ.':'Ð¡ÑÐ°ÑÑÑ Ð¼Ð°ÑÑÑÑÑÐ¾Ð² ÑÑÐ¾ÑÐ½ÑÐµÑÑÑ.'}).catch(()=>{document.getElementById('node-status').textContent='ÐÐ°ÑÑÑÑÑÑ ÑÐ°Ð±Ð¾ÑÐ°ÑÑ; Ð·Ð°Ð¼ÐµÑ Ð²ÑÐµÐ¼ÐµÐ½Ð½Ð¾ Ð½ÐµÐ´Ð¾ÑÑÑÐ¿ÐµÐ½.'});
</script></body></html>"""


def mini_app_page(request):
    """Mini App: ÑÐ¿Ð¸ÑÐ¾Ðº ÑÐ°ÑÐ¸ÑÐ¾Ð². ÐÐ¿Ð»Ð°ÑÐ° Ð¸Ð´ÑÑ ÐºÐ½Ð¾Ð¿ÐºÐ°Ð¼Ð¸ Ð² Ð±Ð¾ÑÐµ (deep-link)."""
    rows = []
    for key, (stars, days, name) in PLANS.items():
        rows.append(
            f'<div class="card"><div><div class="p">{html.escape(name)}</div>'
            f'<div class="d">ÐÐ¾Ð»Ð½ÑÐ¹ Ð´Ð¾ÑÑÑÐ¿, Ð²ÑÐµ Ð½Ð¾Ð´Ñ</div>'
            f'<a class="buy" href="https://t.me/{BOT_USERNAME or "zashishchenny_dostup_bot"}?start=buy_{key}">'
            f'ÐÑÐ¿Ð¸ÑÑ Ð¿Ð¾Ð´Ð¿Ð¸ÑÐºÑ</a></div>'
            f'<div><div class="price">\u2b50 {stars}</div>'
            f'<div class="stars">{days} Ð´Ð½.</div></div></div>')
    page = MINI_APP_HTML.replace("__PLANS__", "\n".join(rows))
    return web.Response(text=page, content_type="text/html")


OPEN_APP_HTML = """<!doctype html>
<html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>ÐÑÐºÑÑÐ²Ð°ÐµÐ¼ Ð¿ÑÐ¸Ð»Ð¾Ð¶ÐµÐ½Ð¸Ðµ â ÐÐ°ÑÐ¸ÑÑÐ½Ð½ÑÐ¹ Ð´Ð¾ÑÑÑÐ¿</title>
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
<h1>ÐÑÐºÑÑÐ²Ð°ÐµÐ¼ Ð¿ÑÐ¸Ð»Ð¾Ð¶ÐµÐ½Ð¸Ðµ</h1>
<p class="lead">ÐÑÐ»Ð¸ Ð½Ð¸ÑÐµÐ³Ð¾ Ð½Ðµ Ð¾ÑÐºÑÑÐ»Ð¾ÑÑ â ÑÐºÐ°ÑÐ°Ð¹ÑÐµ ÐºÐ»Ð¸ÐµÐ½Ñ Ð¸ Ð¾ÑÐºÑÐ¾Ð¹ÑÐµ ÐµÐ³Ð¾ Ð²ÑÑÑÐ½ÑÑ.</p>
<div class="card">
<a class="btn" id="go" href="#">ÐÑÐºÑÑÑÑ Ð¿ÑÐ¸Ð»Ð¾Ð¶ÐµÐ½Ð¸Ðµ</a>
<a class="btn ghost" id="dl" href="#">Ð¡ÐºÐ°ÑÐ°ÑÑ APK Ð´Ð»Ñ Android</a>
<p class="note">ÐÑÐ¸Ð»Ð¾Ð¶ÐµÐ½Ð¸Ðµ ÑÐ°Ð¼Ð¾ Ð¿Ð¾Ð´ÐºÐ»ÑÑÐ¸Ñ ÑÑÑÑÐ¾Ð¹ÑÑÐ²Ð¾ Ðº Ð²Ð°ÑÐµÐ¼Ñ Telegram-Ð°ÐºÐºÐ°ÑÐ½ÑÑ.</p>
</div>
<p class="note">ÐÐ° iPhone Ð¸ Ð½Ð° ÐºÐ¾Ð¼Ð¿ÑÑÑÐµÑÐµ Ð¸ÑÐ¿Ð¾Ð»ÑÐ·ÑÐ¹ÑÐµ ÐºÐ»Ð¸ÐµÐ½Ñ ÑÐ¾ ÑÑÑÐ°Ð½Ð¸ÑÑ Ð¿Ð¾Ð´ÐºÐ»ÑÑÐµÐ½Ð¸Ñ.</p>
</div><script>
var DEEP="__DEEP__",DL="__DL__";
document.getElementById("go").href=DEEP;
document.getElementById("dl").href=DL;
setTimeout(function(){location.href=DEEP;},600);
</script></body></html>"""


async def open_app_page(request):
    """Ð¡ÑÑÐ°Ð½Ð¸ÑÐ°-Ð¼Ð¾ÑÑ: Ð¾ÑÐºÑÑÑÑ Ð½Ð°Ñ Android-ÐºÐ»Ð¸ÐµÐ½Ñ (deep-link) Ð¸Ð»Ð¸ ÑÐºÐ°ÑÐ°ÑÑ APK."""
    tok = request.query.get("device", "").strip()
    deep = app_link(tok)
    html = (OPEN_APP_HTML
            .replace("__DEEP__", json.dumps(deep))
            .replace("__DL__", json.dumps(APK_URL)))
    return web.Response(text=html, content_type="text/html")


async def download_apk(request):
    """ÐÐ¾ÑÑÐ¾ÑÐ½Ð½Ð°Ñ ÑÑÑÐ»ÐºÐ° Ð½Ð° ÑÐºÐ°ÑÐ¸Ð²Ð°Ð½Ð¸Ðµ Android-ÐºÐ»Ð¸ÐµÐ½ÑÐ°."""
    return web.Response(status=302, headers={"Location": APK_URL,
                                            "Cache-Control": "no-store"})


PAY_HTML = """<!doctype html><html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>ÐÐ¿Ð»Ð°ÑÐ° â ÐÐ°ÑÐ¸ÑÑÐ½Ð½ÑÐ¹ Ð´Ð¾ÑÑÑÐ¿</title>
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
<h1>ÐÐ¿Ð»Ð°ÑÐ° Ð¿Ð¾Ð´Ð¿Ð¸ÑÐºÐ¸</h1>
<p class="sub">ÐÐ¿Ð»Ð°ÑÐ° ÐºÐ°ÑÑÐ¾Ð¹ Ð¸Ð»Ð¸ ÑÐµÑÐµÐ· Ð¡ÐÐ. ÐÐ¾ÑÑÑÐ¿ Ð²ÑÐ´Ð°ÑÑÑÑ Ð°Ð²ÑÐ¾Ð¼Ð°ÑÐ¸ÑÐµÑÐºÐ¸ ÑÑÐ°Ð·Ñ Ð¿Ð¾ÑÐ»Ðµ Ð¾Ð¿Ð»Ð°ÑÑ.</p>
<div class="card" id="plans"></div>
<input type="email" id="email" placeholder="Email Ð´Ð»Ñ ÑÐµÐºÐ° (Ð½ÐµÐ¾Ð±ÑÐ·Ð°ÑÐµÐ»ÑÐ½Ð¾)">
<button onclick="go()">ÐÐ¿Ð»Ð°ÑÐ¸ÑÑ</button>
<a class="tg" href="__BOT__">ÐÐ¿Ð»Ð°ÑÐ¸ÑÑ Ð² Telegram Stars</a>
<p class="note">ÐÐ°Ð¶Ð¸Ð¼Ð°Ñ Â«ÐÐ¿Ð»Ð°ÑÐ¸ÑÑÂ», Ð²Ñ ÑÐ¾Ð³Ð»Ð°ÑÐ°ÐµÑÐµÑÑ Ñ ÑÑÐ»Ð¾Ð²Ð¸ÑÐ¼Ð¸ Ð¾ÐºÐ°Ð·Ð°Ð½Ð¸Ñ ÑÑÐ»ÑÐ³Ð¸ Ð¸ Ð¿Ð¾Ð»Ð¸ÑÐ¸ÐºÐ¾Ð¹ ÐºÐ¾Ð½ÑÐ¸Ð´ÐµÐ½ÑÐ¸Ð°Ð»ÑÐ½Ð¾ÑÑÐ¸.<br>
ÐÐ¿Ð»Ð°ÑÐ° Ð² ÑÑÐ±Ð»ÑÑ Ð¿Ð¾ÑÑÑÐ¿Ð°ÐµÑ Ð½Ð°Ð¿ÑÑÐ¼ÑÑ Ð¿ÑÐ¾Ð´Ð°Ð²ÑÑ; ÑÐµÐº ÑÐ°Ð¼Ð¾Ð·Ð°Ð½ÑÑÐ¾Ð³Ð¾ Ð²ÑÐ´Ð°ÑÑÑÑ Ð¿Ð¾ Ð·Ð°Ð¿ÑÐ¾ÑÑ.</p>
</div>
<script>
const PLANS=[__PLAN_ROWS__];
const UID=__UID__;
window.__plan=PLANS[0].id;
document.getElementById('plans').innerHTML=PLANS.map(p=>
 `<div class="plan"><div><div class="nm">${p.name}</div><div class="ds">${p.days} Ð´Ð½ÐµÐ¹ Ð´Ð¾ÑÑÑÐ¿Ð°</div></div>`+
 `<div class="pr">${p.price} â½</div></div>`).join('');
async function go(){
 const btn=document.querySelector('button'); btn.textContent='Ð¡Ð¾Ð·Ð´Ð°ÑÐ¼ Ð·Ð°ÐºÐ°Ð·â¦'; btn.disabled=true;
 try{
  const r=await fetch('/api/pay/create',{method:'POST',headers:{'Content-Type':'application/json'},
   body:JSON.stringify({uid:UID,plan:window.__plan,email:document.getElementById('email').value})});
  const j=await r.json();
  if(j.pay_url){location.href=j.pay_url;return;}
  if(j.order){location.href='/pay/done?order='+encodeURIComponent(j.order);return;}
  alert(j.error||'ÐÐµ ÑÐ´Ð°Ð»Ð¾ÑÑ ÑÐ¾Ð·Ð´Ð°ÑÑ Ð·Ð°ÐºÐ°Ð·');
 }catch(e){alert('ÐÐµÑ ÑÐ²ÑÐ·Ð¸ Ñ ÑÐµÑÐ²ÐµÑÐ¾Ð¼');}
 btn.textContent='ÐÐ¿Ð»Ð°ÑÐ¸ÑÑ'; btn.disabled=false;
}
document.querySelectorAll('.plan').forEach((el,i)=>el.onclick=()=>{window.__plan=PLANS[i].id;
 document.querySelector('button').textContent='ÐÐ¿Ð»Ð°ÑÐ¸ÑÑ '+PLANS[i].price+' â½';});
</script></body></html>"""

PAY_DONE_HTML = """<!doctype html><html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>ÐÐ°ÐºÐ°Ð· â ÐÐ°ÑÐ¸ÑÑÐ½Ð½ÑÐ¹ Ð´Ð¾ÑÑÑÐ¿</title>
<style>body{margin:0;font:16px/1.6 -apple-system,Segoe UI,Roboto,sans-serif;background:#07121A;color:#E8F1F5;
.wrap{max-width:520px;margin:0 auto;padding:28px 20px}h1{font-size:22px}
.card{background:#0E1E29;border-radius:14px;padding:18px;margin:18px 0}
a{display:block;background:#4FD1C5;color:#07121A;text-decoration:none;text-align:center;border-radius:12px;padding:15px;font-weight:700;margin-top:10px}
.note{color:#8FA7B3;font-size:13px}</style></head><body><div class="wrap">
<h1 id="h">ÐÑÐ¾Ð²ÐµÑÑÐµÐ¼ Ð¾Ð¿Ð»Ð°ÑÑâ¦</h1><div class="card" id="c"></div>
<a id="tg" href="__BOT__">ÐÑÐºÑÑÑÑ Ð±Ð¾Ñ Ð¸ Ð¿Ð¾Ð»ÑÑÐ¸ÑÑ Ð´Ð¾ÑÑÑÐ¿</a>
<a id="dl" href="/download" style="background:#1B3040;color:#E8F1F5">Ð¡ÐºÐ°ÑÐ°ÑÑ Ð¿ÑÐ¸Ð»Ð¾Ð¶ÐµÐ½Ð¸Ðµ</a>
<p class="note">ÐÐ¾ÑÑÑÐ¿ Ð½Ð°ÑÐ¸ÑÐ»ÑÐµÑÑÑ Ð°Ð²ÑÐ¾Ð¼Ð°ÑÐ¸ÑÐµÑÐºÐ¸ Ð² ÑÐµÑÐµÐ½Ð¸Ðµ Ð¼Ð¸Ð½ÑÑÑ. ÐÑÐ»Ð¸ Ð±Ð¾Ñ Ð½Ðµ Ð¿Ð¾ÐºÐ°Ð·Ð°Ð» Ð¿Ð¾Ð´Ð¿Ð¸ÑÐºÑ â Ð½Ð°Ð¿Ð¸ÑÐ¸ÑÐµ Ð² Ð¿Ð¾Ð´Ð´ÐµÑÐ¶ÐºÑ, Ð½Ð¾Ð¼ÐµÑ Ð·Ð°ÐºÐ°Ð·Ð° ÑÐºÐ°Ð¶Ð¸ÑÐµ.</p>
</div><script>
const oid=__ORDER__;
async function poll(){const r=await fetch('/api/pay/status?order='+encodeURIComponent(oid));
 const j=await r.json();
 document.getElementById('c').innerHTML='<div>ÐÐ°ÐºÐ°Ð· <b>'+oid+'</b></div><div>Ð¡ÑÐ¼Ð¼Ð°: '+j.amount+' â½</div><div>Ð¡ÑÐ°ÑÑÑ: <b>'+j.status+'</b></div>';
 if(j.status==='paid'){document.getElementById('h').textContent='ÐÐ¿Ð»Ð°ÑÐ° Ð¿Ð¾Ð»ÑÑÐµÐ½Ð° â Ð´Ð¾ÑÑÑÐ¿ Ð²ÑÐ´Ð°Ð½';return;}
 setTimeout(poll,3000);}
poll();</script></body></html>"""


async def pay_page(request):
    """Ð¡ÑÑÐ°Ð½Ð¸ÑÐ° Ð¾Ð¿Ð»Ð°ÑÑ Ð² ÑÑÐ±Ð»ÑÑ. ÐÐ¾ÑÑÑÐ¿Ð½Ð° Ð²ÑÐµÐ¼, ÐºÑÐ¾ Ð¿ÑÐ¸ÑÑÐ» Ñ Ð»ÐµÐ½Ð´Ð¸Ð½Ð³Ð°."""
    rows = []
    for key, (price, days) in ruble_pay.RUB_PLANS.items():
        name = {"1d": "1 Ð´ÐµÐ½Ñ", "7d": "7 Ð´Ð½ÐµÐ¹", "30d": "30 Ð´Ð½ÐµÐ¹",
                "90d": "90 Ð´Ð½ÐµÐ¹", "365d": "365 Ð´Ð½ÐµÐ¹"}.get(key, key)
        rows.append('{"id":"%s","name":"%s","days":%d,"price":%d}' % (key, name, days, price))
    bot_url = "https://t.me/zashishchenny_dostup_bot"
    uid = request.query.get("uid", "0")
    html = (PAY_HTML.replace("__PLAN_ROWS__", ",".join(rows))
                   .replace("__BOT__", bot_url)
                   .replace("__UID__", uid or "0"))
    return web.Response(text=html, content_type="text/html")


async def pay_done_page(request):
    """Ð¡ÑÑÐ°Ð½Ð¸ÑÐ° Ð¿Ð¾ÑÐ»Ðµ Ð¾Ð¿Ð»Ð°ÑÑ: Ð¾Ð¿ÑÐ¾Ñ ÑÑÐ°ÑÑÑÐ° Ð·Ð°ÐºÐ°Ð·Ð°."""
    oid = request.query.get("order", "")
    bot_url = "https://t.me/zashishchenny_dostup_bot"
    html = PAY_DONE_HTML.replace("__ORDER__", json.dumps(oid)).replace("__BOT__", bot_url)
    return web.Response(text=html, content_type="text/html")


async def pay_create_api(request):
    """POST /api/pay/create â ÑÐ¾Ð·Ð´Ð°ÑÑ Ð·Ð°ÐºÐ°Ð· Ð½Ð° Ð¾Ð¿Ð»Ð°ÑÑ Ð² ÑÑÐ±Ð»ÑÑ."""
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
    """GET /api/pay/status?order=... â ÑÑÐ°ÑÑÑ Ð·Ð°ÐºÐ°Ð·Ð°."""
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
    """POST /api/pay/webhook â ÑÐ²ÐµÐ´Ð¾Ð¼Ð»ÐµÐ½Ð¸Ðµ Ð¿ÑÐ¾Ð²Ð°Ð¹Ð´ÐµÑÐ° Ð¾Ð± ÑÑÐ¿ÐµÑÐ½Ð¾Ð¹ Ð¾Ð¿Ð»Ð°ÑÐµ.

    ÐÐ¾Ð´ÑÐ²ÐµÑÐ¶Ð´Ð°ÐµÑ Ð·Ð°ÐºÐ°Ð·, Ð¿ÑÐ¾Ð´Ð»ÐµÐ²Ð°ÐµÑ Ð´Ð¾ÑÑÑÐ¿ Ð¸ ÑÐ²ÐµÐ´Ð¾Ð¼Ð»ÑÐµÑ Ð¿Ð¾Ð»ÑÐ·Ð¾Ð²Ð°ÑÐµÐ»Ñ Ð² Ð±Ð¾ÑÐµ.
    """
    secret = os.getenv("PAY_WEBHOOK_SECRET", "")
    # ÐÐµÐ· ÑÐµÐºÑÐµÑÐ° Ð²ÐµÐ±ÑÑÐº Ð·Ð°ÐºÑÑÑ: Ð¸Ð½Ð°ÑÐµ Ð»ÑÐ±Ð¾Ð¹ Ð¼Ð¾Ð³ ÑÐ¾Ð·Ð´Ð°ÑÑ Ð·Ð°ÐºÐ°Ð· Ð¸ ÑÐ°Ð¼ Â«Ð¿Ð¾Ð´ÑÐ²ÐµÑÐ´Ð¸ÑÑÂ» Ð¾Ð¿Ð»Ð°ÑÑ.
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
                "â <b>ÐÐ¿Ð»Ð°ÑÐ° Ð¿Ð¾Ð»ÑÑÐµÐ½Ð°</b>\n\n"
                "Ð¢Ð°ÑÐ¸Ñ: %s Ð´Ð½ÐµÐ¹. ÐÐ¾ÑÑÑÐ¿ Ð´Ð¾: %s\n\n"
                "ÐÐ¾Ð´Ð¿Ð¸ÑÐºÐ° Ð¸ ÐºÐ¾Ð½ÑÐ¸Ð³Ð¸:\n<code>%s</code>\n\n"
                "ÐÑÐ¸Ð»Ð¾Ð¶ÐµÐ½Ð¸Ðµ: /download",
                parse_mode=ParseMode.HTML)
        except Exception as e:
            log.warning("rub pay notify failed uid=%s: %s", uid, e)
    return web.json_response({"ok": True, "until": until})


async def terms_page(request):
    return web.Response(text=TERMS_HTML, content_type="text/html")

def admin_ok(request):
    """ÐÐ¾ÑÑÑÐ¿ ÑÐ¾Ð»ÑÐºÐ¾ Ð´Ð»Ñ Ð°Ð´Ð¼Ð¸Ð½Ð°: Ð·Ð°Ð³Ð¾Ð»Ð¾Ð²Ð¾Ðº X-Admin-Token Ð¸Ð»Ð¸ uid Ð² query."""
    # Ð¢Ð¾Ð»ÑÐºÐ¾ Ð¿Ð¾ ÑÐµÐºÑÐµÑÐ½Ð¾Ð¼Ñ ÑÐ¾ÐºÐµÐ½Ñ. Ð Ð°Ð½ÑÑÐµ ÑÐ²Ð°ÑÐ°Ð»Ð¾ ?uid=<ADMIN_ID> â ÑÑÐ¾ Ð¿ÑÐ±Ð»Ð¸ÑÐ½Ð¾Ðµ ÑÐ¸ÑÐ»Ð¾,
    # Ð¸ Ð»ÑÐ±Ð¾Ð¹ Ð¼Ð¾Ð³ Ð´ÑÑÐ½ÑÑÑ /api/grant, /api/db, /api/purge, /api/refund.
    import hmac
    tok = os.getenv("ADMIN_TOKEN", "")
    if not tok:
        return False
    got = request.headers.get("X-Admin-Token", "") or request.query.get("token", "")
    return bool(got) and hmac.compare_digest(got, tok)

async def provision_api(request):
    """Ð¡Ð¾Ð·Ð´Ð°ÑÑ ÐºÐ»Ð¸ÐµÐ½ÑÐ° Xray Ð´Ð»Ñ Ð¿Ð¾Ð»ÑÐ·Ð¾Ð²Ð°ÑÐµÐ»Ñ (ops)."""
    if not admin_ok(request):
        return web.json_response({"error": "forbidden"}, status=403)
    uid = int(request.query.get("uid", "0"))
    ok = await provision(uid)
    u = get_user(uid)
    return web.json_response({"uid": uid, "ok": ok, "uuid": u.get("uuid"),
                              "provisioned": u.get("provisioned", 0)})

async def restore_api(request):
    """ÐÐ¾ÑÑÑÐ°Ð½Ð¾Ð²Ð¸ÑÑ Ð·Ð°Ð¿Ð¸ÑÑ Ð¿Ð¾Ð»ÑÐ·Ð¾Ð²Ð°ÑÐµÐ»Ñ (ops): uuid + ÑÑÐ¸Ð°Ð» + provisioned."""
    if not admin_ok(request):
        return web.json_response({"error": "forbidden"}, status=403)
    uid = int(request.query.get("uid", "0"))
    uuid_ = request.query.get("uuid", "").strip()
    if not uuid_:
        return web.json_response({"error": "uuid required"}, status=400)
    hours = int(request.query.get("trial_hours", "0"))
    now = int(time.time())
    get_user(uid)  # Ð³Ð°ÑÐ°Ð½ÑÐ¸ÑÑÐµÐ¼, ÑÑÐ¾ ÑÑÑÐ¾ÐºÐ° ÐµÑÑÑ â Ð¸Ð½Ð°ÑÐµ UPDATE Ð½Ð¸ÑÐµÐ³Ð¾ Ð½Ðµ Ð¼ÐµÐ½ÑÐµÑ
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
    """ÐÐ¾Ð¼ÐµÑÐ¸ÑÑ Ð¿Ð»Ð°ÑÑÐ¶ Ð²Ð¾Ð·Ð²ÑÐ°ÑÐ¾Ð¼, ÐÐ Ð¾ÑÐ½Ð¸Ð¼Ð°Ñ Ð´Ð¾ÑÑÑÐ¿ (Ð´Ð»Ñ ÑÐµÑÑÐ¾Ð²ÑÑ Ð¾Ð¿Ð»Ð°Ñ)."""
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
    """Ð£Ð´Ð°Ð»Ð¸ÑÑ Ð·Ð°Ð¿Ð¸ÑÑ Ð¿Ð¾Ð»ÑÐ·Ð¾Ð²Ð°ÑÐµÐ»Ñ Ð¸ ÐµÐ³Ð¾ ÐºÐ»Ð¸ÐµÐ½ÑÐ° Ñ Ð½Ð¾Ð´ (ops, Ð´Ð»Ñ ÑÐ¸ÑÑÐºÐ¸ ÑÐµÑÑÐ¾Ð²ÑÑ)."""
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
    """ÐÑÐ´Ð°ÑÑ Ð´Ð¾ÑÑÑÐ¿ Ð½Ð° N Ð´Ð½ÐµÐ¹ Ð¿Ð¾ Telegram ID (Ð°Ð´Ð¼Ð¸Ð½).

    uid = Telegram user id â Ð¾Ð½ Ð¶Ðµ ÐºÐ»ÑÑ Ð² ÑÐ°Ð±Ð»Ð¸ÑÐµ users, Ð¿Ð¾ÑÑÐ¾Ð¼Ñ
    Ð´ÑÑÐ³Ð¾Ð¹ Ð±Ð¾Ñ (ÐÐÐÐ¢ÐÐÐ¡Ð¢) Ð¼Ð¾Ð¶ÐµÑ Ð²ÑÐ·Ð²Ð°ÑÑ ÑÑÐ¾Ñ ÑÐ½Ð´Ð¿Ð¾Ð¸Ð½Ñ Ð¿Ð¾ id Ð¿Ð¾Ð±ÐµÐ´Ð¸ÑÐµÐ»Ñ.
    """
    if not admin_ok(request):
        return web.json_response({"error": "forbidden"}, status=403)
    uid = int(request.query.get("uid", "0") or 0)
    days = float(request.query.get("days", "1") or 1)
    if uid <= 0:
        return web.json_response({"error": "uid required"}, status=400)
    note = request.query.get("note", "")[:120]
    get_user(uid)
    prov = await provision(uid)
    until = grant_days(uid, days)
    u = get_user(uid)
    return web.json_response({"ok": True, "uid": uid, "uuid": u.get("uuid"),
                              "sub_until": until, "days": days, "provisioned": prov,
                              "sub_url": sub_url(u.get("uuid", "")), "note": note})

async def nodes_override_api(request):
    """ÐÐ°Ð¿Ð¸ÑÐ°ÑÑ Ð¿ÐµÑÐµÐºÑÑÑÐ¸Ñ Ð½Ð¾Ð´ (ÑÐ¾ÑÐ°ÑÐ¸Ñ ÐºÐ»ÑÑÐµÐ¹) Ð½Ð° volume. Ð¢Ð¾Ð»ÑÐºÐ¾ Ð°Ð´Ð¼Ð¸Ð½."""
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
    """Ð¡Ð°Ð¼Ð¾Ð¿ÑÐ¾Ð²ÐµÑÐºÐ° Ð¿Ð¾Ð´Ð¿Ð¸ÑÐºÐ¸: Ð²ÑÐµ ÑÑÑÐ»ÐºÐ¸ Ð½Ð° Ð¼ÐµÑÑÐµ, Ð¿Ð°ÑÐ°Ð¼ÐµÑÑÑ ÐºÐ¾ÑÑÐµÐºÑÐ½Ñ, Ð½Ð¾Ð´Ñ Ð¾ÑÐ²ÐµÑÐ°ÑÑ."""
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
    """Ð Ð°Ð·Ð±Ð¸Ð²ÐºÐ° Ð²Ð¾ÑÐ¾Ð½ÐºÐ¸ Ð¿Ð¾ Ð¸ÑÑÐ¾ÑÐ½Ð¸ÐºÐ°Ð¼ ÑÑÐ°ÑÐ¸ÐºÐ°: ÑÑÐ°ÑÑÑ, Ð¾Ð¿Ð»Ð°ÑÑ, Ð²ÑÑÑÑÐºÐ°."""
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
    """Ð¡ÑÑÑÑÐ¸ÐºÐ¸ ÐºÐ¾Ð½ÑÐµÐ½Ñ-Ð¼Ð°ÑÐ¸Ð½Ñ: ÑÐºÐ¾Ð»ÑÐºÐ¾ Ð¿Ð¾ÑÑÐ¾Ð² Ð² Ð¾ÑÐµÑÐµÐ´Ð¸, Ð¾Ð¿ÑÐ±Ð»Ð¸ÐºÐ¾Ð²Ð°Ð½Ð¾, Ð·Ð°Ð±Ð»Ð¾ÐºÐ¸ÑÐ¾Ð²Ð°Ð½Ð¾."""
    try:
        q = c.execute("SELECT status, COUNT(*) n FROM posts GROUP BY status").fetchall()
        d = {r["status"]: r["n"] for r in q}
        return {"queued": d.get("queued", 0), "published": d.get("published", 0),
                "blocked": d.get("blocked", 0), "failed": d.get("failed", 0)}
    except Exception:
        return {}


async def analytics_api(request):
    """Ð¡Ð²Ð¾Ð´Ð½Ð°Ñ Ð°Ð½Ð°Ð»Ð¸ÑÐ¸ÐºÐ°: Ð¾Ð¿Ð»Ð°ÑÑ, Ð²Ð¾Ð·Ð²ÑÐ°ÑÑ, ÑÐ´ÐµÑÐ¶Ð°Ð½Ð¸Ðµ, ÑÐ°ÑÐ¸ÑÑ, ÑÑÐ¾Ð¸Ð¼Ð¾ÑÑÑ ÐºÐ»Ð¸ÐµÐ½ÑÐ°."""
    # Ð¢Ð¾Ð»ÑÐºÐ¾ Ð´Ð»Ñ Ð°Ð´Ð¼Ð¸Ð½Ð°: ÑÐ²Ð¾Ð´ÐºÐ° Ð¿Ð¾ Ð²ÑÑÑÑÐºÐµ Ð¸ ÑÐ´ÐµÑÐ¶Ð°Ð½Ð¸Ñ Ð½Ðµ Ð´Ð¾Ð»Ð¶Ð½Ð° Ð±ÑÑÑ Ð¿ÑÐ±Ð»Ð¸ÑÐ½Ð¾Ð¹.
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
    # ÑÐ´ÐµÑÐ¶Ð°Ð½Ð¸Ðµ: Ð¸Ð· Ð¿Ð»Ð°ÑÑÑÐ¸Ñ Ð·Ð° 30 Ð´Ð½ÐµÐ¹ ÑÐºÐ¾Ð»ÑÐºÐ¾ Ð¿ÑÐ¾Ð´Ð»Ð¸Ð»Ð¸ÑÑ (ÑÐ¾Ð²ÐµÑÑÐ¸Ð»Ð¸ Ð²ÑÐ¾ÑÑÑ Ð¾Ð¿Ð»Ð°ÑÑ)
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
    """Ð¡ÑÐ°ÑÐ¸ÑÑÐ¸ÐºÐ° Ð¿Ð»Ð°ÑÐµÐ¶ÐµÐ¹ Ð¸ ÑÐ¾ÑÑÐ¾ÑÐ½Ð¸Ðµ ÐºÐ»Ð¸ÐµÐ½ÑÐ¾Ð² (ops)."""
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
    """Ð¡Ð¾ÑÑÐ¾ÑÐ½Ð¸Ðµ ÐÐ Ð¿Ð¾ Ð¿Ð¾Ð»ÑÐ·Ð¾Ð²Ð°ÑÐµÐ»Ñ (ops)."""
    if not admin_ok(request):
        return web.json_response({"error": "forbidden"}, status=403)
    uid = int(request.query.get("uid", "0"))
    u = get_user(uid)
    with db() as c:
        pays = [dict(r) for r in c.execute("SELECT * FROM payments WHERE uid=? ORDER BY ts DESC LIMIT 10", (uid,)).fetchall()]
    # ÐºÐ°ÑÑÐ° Ð´Ð¾Ð»Ð¶Ð½Ð° Ð¾ÑÑÐ°Ð¶Ð°ÑÑ ÑÐµÐ°Ð»ÑÐ½Ð¾Ðµ ÑÐ¾ÑÑÐ¾ÑÐ½Ð¸Ðµ Ð½Ð¾Ð´, Ð¸Ð½Ð°ÑÐµ Ð² Ð½ÐµÐ¹ ÐºÐ¾Ð¿ÑÑÑÑ Ð¼ÑÑÑÐ²ÑÐµ uuid
    try:
        await xray_admin.recover_map()
    except Exception as e:
        log.error("recover_map failed: %s", traceback.format_exc())
        return web.json_response({"user": u, "payments": pays, "error": str(e)[:300],
                                  "clients": xray_admin._load_map()})
    return web.json_response({"user": u, "payments": pays,
                              "clients": xray_admin._load_map()})

async def refund_api(request):
    """ÐÐ°ÑÐ¸ÐºÑÐ¸ÑÐ¾Ð²Ð°ÑÑ Ð²Ð¾Ð·Ð²ÑÐ°Ñ: Ð¿Ð»Ð°ÑÑÐ¶ -> refunded, Ð´Ð¾ÑÑÑÐ¿ ÑÐ½ÑÑÑ, ÐºÐ»Ð¸ÐµÐ½ÑÐ° ÑÐ½ÐµÑÑÐ¸ (ops)."""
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
    # Ð´Ð¾ÑÑÑÐ¿ ÑÐ½Ð¸Ð¼Ð°ÐµÐ¼ Ð¿Ð¾Ð»Ð½Ð¾ÑÑÑÑ: Ð¸ Ð¿Ð¾Ð´Ð¿Ð¸ÑÐºÑ, Ð¸ ÑÑÐ¸Ð°Ð»
    set_user(uid, sub_until=0, trial_until=0, trial_used=1, refunded=1)
    u = get_user(uid)
    # ÐºÐ»Ð¸ÐµÐ½ÑÐ° Xray ÑÐ½Ð¾ÑÐ¸Ð¼ Ñ Ð½Ð¾Ð´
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
    """ÐÐ°Ð¿ÑÑÑÐ¸ÑÑ Ð¿ÑÐ¾ÑÐ¾Ð´ Ð¾ÑÐ¸ÑÑÐºÐ¸ Ð²ÑÑÑÐ½ÑÑ + Ð¿Ð¾ÐºÐ°Ð·Ð°ÑÑ ÑÐ¾ÑÑÐ¾ÑÐ½Ð¸Ðµ (ops)."""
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
    """ÐÐ¸Ð°Ð³Ð½Ð¾ÑÑÐ¸ÐºÐ°: Ð¿ÑÐ¾Ð³Ð½Ð°ÑÑ recover_map Ð¸ Ð²ÐµÑÐ½ÑÑÑ ÑÑÐµÐ¹ÑÐ±ÐµÐº, ÐµÑÐ»Ð¸ ÑÑÐ¾-ÑÐ¾ Ð¿Ð°Ð´Ð°ÐµÑ."""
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
    """Ð¡Ð¿Ð¸ÑÐ¾Ðº ÐºÐ»Ð¸ÐµÐ½ÑÐ¾Ð², Ð·Ð°Ð²ÐµÐ´ÑÐ½Ð½ÑÑ Ð½Ð° Ð½Ð¾Ð´Ð°Ñ."""
    if not admin_ok(request):
        return web.json_response({"error": "forbidden"}, status=403)
    return web.json_response({"clients": xray_admin._load_map()})

_nodes_cache = {"ts": 0, "rows": []}


async def nodes_api(request):
    """ÐÐ¾ÑÐ¾Ð²Ð½Ð¾ÑÑÑ Ð½Ð¾Ð´: Ð¿Ð¾Ð»Ð½ÑÐ¹ ÑÐ¿Ð¸ÑÐ¾Ðº Ð¼Ð°ÑÑÑÑÑÐ¾Ð² + Ð¸Ñ Ð¶Ð¸Ð²Ð¾Ðµ ÑÐ¾ÑÑÐ¾ÑÐ½Ð¸Ðµ.

    Ð Ð°Ð½ÑÑÐµ Ð¾ÑÐ²ÐµÑ ÑÐ¾Ð´ÐµÑÐ¶Ð°Ð» ÑÐ¾Ð»ÑÐºÐ¾ ÑÐµ ÑÐ¾ÑÑÑ, Ð´Ð¾ ÐºÐ¾ÑÐ¾ÑÑÑ Ð´Ð¾ÑÑÐ» SSH-Ð¾Ð¿ÑÐ¾Ñ: Ð¿ÑÐ¸
    Ð½ÐµÐ´Ð¾ÑÑÑÐ¿Ð½Ð¾Ð¼ SSH ÑÐ¿Ð¸ÑÐ¾Ðº Ð²ÑÐ³Ð»ÑÐ´ÐµÐ» Ð¿ÑÑÑÑÐ¼ (2 Ð¸Ð· 7), ÑÐ¾ÑÑ Ð¼Ð°ÑÑÑÑÑÑ ÑÐ°Ð±Ð¾ÑÐ°Ð»Ð¸.
    Ð¢ÐµÐ¿ÐµÑÑ Ð¾ÑÐ´Ð°ÑÐ¼ Ð²ÑÐµ Ð¼Ð°ÑÑÑÑÑÑ Ð¸Ð· ÐºÐ¾Ð½ÑÐ¸Ð³ÑÑÐ°ÑÐ¸Ð¸, Ð° SSH-ÑÑÐ°ÑÑÑ Ð½Ð°ÐºÐ»Ð°Ð´ÑÐ²Ð°ÐµÐ¼
    ÑÐ²ÐµÑÑÑ; ÑÐ°Ð¹Ð¼Ð°ÑÑ ÑÐ½Ð¸Ð¶ÐµÐ½, ÑÑÐ¾Ð±Ñ Ð·Ð°Ð¿ÑÐ¾Ñ Ð½Ðµ Ð²Ð¸ÑÐµÐ» Ð´Ð¾Ð»ÑÑÐµ ÐºÐ»Ð¸ÐµÐ½ÑÑÐºÐ¾Ð³Ð¾.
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
    """GET /api/speed â Ð·Ð°Ð´ÐµÑÐ¶ÐºÐ¸ Ð´Ð¾ Ð½Ð¾Ð´; ?download=1 Ð¾ÑÐ´Ð°ÑÑ ÑÐµÑÑÐ¾Ð²ÑÐ¹ Ð¿Ð¾ÑÐ¾Ðº Ð´Ð»Ñ ÑÐµÑÑÐ½Ð¾Ð³Ð¾ Ð·Ð°Ð¼ÐµÑÐ°."""
    if request.query.get("download") == "1":
        size = 1024 * 1024
        try:
            size = int(request.query.get("size", str(size)))
        except Exception:
            pass
        size = max(64 * 1024, min(size, 8 * 1024 * 1024))
        # Ð¡Ð»ÑÑÐ°Ð¹Ð½ÑÐµ Ð±Ð°Ð¹ÑÑ: ÑÐ¶Ð°ÑÐ¸Ðµ Ð½Ðµ Ð¸ÑÐºÐ°Ð¶Ð°ÐµÑ Ð·Ð°Ð¼ÐµÑ.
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
    """ÐÑÐ±Ð°Ñ Ð½ÐµÐ¾Ð±ÑÐ°Ð±Ð¾ÑÐ°Ð½Ð½Ð°Ñ Ð¾ÑÐ¸Ð±ÐºÐ° â 500 Ñ ÑÑÐµÐ¹ÑÐ±ÐµÐºÐ¾Ð¼ Ð² Ð¾ÑÐ²ÐµÑÐµ (Ð² Ð¿ÑÐ¾Ð´Ðµ ÑÑÐ¾ ÑÐ¸Ð½Ð¸ÑÑÑ Ð±ÑÑÑÑÐ¾)."""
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
    # ÐÐ¾Ð»ÑÐ·Ð¾Ð²Ð°ÑÐµÐ»Ð¸ Ð¼Ð¾Ð±Ð¸Ð»ÑÐ½ÑÑ Ð¾Ð¿ÐµÑÐ°ÑÐ¾ÑÐ¾Ð² ÑÐ°ÑÑÐ¾ Ð´ÐµÐ»ÑÑ Ð¾Ð´Ð¸Ð½ Ð²Ð½ÐµÑÐ½Ð¸Ð¹ IP (CGNAT),
    # Ð¿Ð¾ÑÑÐ¾Ð¼Ñ Ð»Ð¸Ð¼Ð¸ÑÐ¸ÑÑÐµÐ¼ Ð¾ÑÐ´ÐµÐ»ÑÐ½Ð¾ ÑÑÑÐ°Ð½Ð¾Ð²ÐºÑ Ð¸ Ð¾ÑÑÐ°Ð²Ð»ÑÐµÐ¼ ÑÐ¸ÑÐ¾ÐºÐ¸Ð¹ Ð¾Ð±ÑÐ¸Ð¹ Ð¿ÑÐµÐ´ÐµÐ» Ð¿Ð¾ IP.
    if len(hits) >= 8 or len(ip_hits) >= 60:
        return web.json_response({"ok": False, "error": "bootstrap limit"}, status=429)
    hits.append(now); BOOTSTRAP_WINDOW[install_key] = hits
    ip_hits.append(now); BOOTSTRAP_WINDOW[ip] = ip_hits
    uid = -(int(hashlib.sha256(("zd-bootstrap:" + install).encode()).hexdigest()[:14], 16) or 1)
    u = get_user(uid)
    if state_of(u)[0] == "none":
        set_user(uid, trial_until=now + 7200, trial_used=1)
        u = get_user(uid)
    # ÐÐ»Ð¸ÐµÐ½Ñ Ð¾Ð±ÑÐ·Ð°Ð½ Ð±ÑÑÑ Ð¿ÑÐ¾Ð²Ð¸Ð¶ÐµÐ½ Ð½Ð° Ð½Ð¾Ð´Ð°Ñ: Ð¸Ð½Ð°ÑÐµ Reality Ð¾ÑÐºÐ»Ð¾Ð½Ð¸Ñ UUID Ð¸ ÑÑÐ°ÑÐ¸ÐºÐ° Ð½Ðµ Ð±ÑÐ´ÐµÑ,
    # ÑÐ¾ÑÑ Ð·Ð½Ð°ÑÐ¾Ðº VPN Ð½Ð° ÑÐµÐ»ÐµÑÐ¾Ð½Ðµ ÑÐ¶Ðµ Ð³Ð¾ÑÐ¸Ñ.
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
                              "until": until, "uid": uid, "days": 0, "plan": "ÐÐµÑÐ²Ð¸ÑÐ½ÑÐ¹ Ð´Ð¾ÑÑÑÐ¿",
                              "ping": route_ping(server), "device": token, "uuid": u["uuid"]},
                             headers={"Cache-Control": "no-store"})

async def promo_redeem_api(request):
    """POST /api/promo/redeem â Ð°ÐºÑÐ¸Ð²Ð°ÑÐ¸Ñ Ð¿ÑÐ¾Ð¼Ð¾ÐºÐ¾Ð´Ð° Ð¸Ð· Ð¿ÑÐ¸Ð»Ð¾Ð¶ÐµÐ½Ð¸Ñ.

    Ð¢ÐµÐ»Ð¾: {"device": "<ÑÐ¾ÐºÐµÐ½ ÑÑÑÑÐ¾Ð¹ÑÑÐ²Ð°>", "code": "<ÐºÐ¾Ð´>"}.
    ÐÑÐ¾Ð´Ð»ÐµÐ²Ð°ÐµÑ Ð´Ð¾ÑÑÑÐ¿ ÑÐ¾Ð³Ð¾ ÑÑÑÑÐ¾Ð¹ÑÑÐ²Ð°, ÐºÐ¾ÑÐ¾ÑÐ¾Ðµ Ð°ÐºÑÐ¸Ð²Ð¸ÑÑÐµÑ ÐºÐ¾Ð´.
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
        # ÐÑÐ¾Ð´Ð»ÐµÐ²Ð°ÐµÐ¼ Ð´Ð¾ÑÑÑÐ¿: Ðº ÑÐµÐºÑÑÐµÐ¼Ñ ÑÑÐ¾ÐºÑ Ð¸Ð»Ð¸, ÐµÑÐ»Ð¸ ÐµÐ³Ð¾ Ð½ÐµÑ, Ð¾Ñ ÑÐµÐºÑÑÐµÐ³Ð¾ Ð¼Ð¾Ð¼ÐµÐ½ÑÐ°.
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
    """POST /api/promo/gen â Ð³ÐµÐ½ÐµÑÐ°ÑÐ¸Ñ Ð¿ÑÐ¾Ð¼Ð¾ÐºÐ¾Ð´Ð¾Ð² (ÑÐ¾Ð»ÑÐºÐ¾ Ð°Ð´Ð¼Ð¸Ð½).

    Ð¢ÐµÐ»Ð¾: {"type": "d7", "count": 10, "ttl": 0, "total": 1, "prefix": "ZD", "note": ""}.
    type â ÐºÐ»ÑÑ Ð¸Ð· promo_codes.PROMO_TYPES. total â ÑÐºÐ¾Ð»ÑÐºÐ¾ ÑÐ°Ð· Ð¼Ð¾Ð¶Ð½Ð¾ Ð¿ÑÐ¸Ð¼ÐµÐ½Ð¸ÑÑ ÐºÐ¾Ð´
    (0 = Ð±ÐµÐ· Ð¾Ð³ÑÐ°Ð½Ð¸ÑÐµÐ½Ð¸Ñ). ttl â ÑÑÐ¾Ðº Ð¶Ð¸Ð·Ð½Ð¸ ÐºÐ¾Ð´Ð° Ð² ÑÐ°ÑÐ°Ñ (0 = Ð±ÐµÑÑÑÐ¾ÑÐ½ÑÐ¹).

    ÐÑÐ¶ÐµÐ½ Ð´Ð»Ñ ÑÐ°Ð·Ð´Ð°ÑÐ¸ ÐºÐ¾Ð´Ð¾Ð² Ð·Ð½Ð°ÐºÐ¾Ð¼ÑÐ¼ Ð¸ Ð´Ð»Ñ Ð¿ÑÐ¸Ð·Ð¾Ð² ÑÐ¾Ð·ÑÐ³ÑÑÑÐ°: ÐºÐ¾Ð´Ñ Ð²ÑÐ´Ð°ÑÑÑÑ
    ÑÐ¿Ð¸ÑÐºÐ¾Ð¼, Ð¿ÑÐ¸Ð¼ÐµÐ½ÑÑÑÑÑ Ð² Ð¿ÑÐ¸Ð»Ð¾Ð¶ÐµÐ½Ð¸Ð¸ ÑÐµÑÐµÐ· /api/promo/redeem.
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
    """GET /api/client-config?device=<token>[&route=<Ð¸Ð¼Ñ Ð¼Ð°ÑÑÑÑÑÐ°>] â ÐºÐ¾Ð½ÑÐ¸Ð³ Ð´Ð»Ñ ÐºÐ»Ð¸ÐµÐ½ÑÐ°.

    ÐÐ»Ð¸ÐµÐ½Ñ Ð¿ÐµÑÐµÐ±Ð¸ÑÐ°ÐµÑ Ð¼Ð°ÑÑÑÑÑÑ: ÐµÑÐ»Ð¸ ÑÐµÐºÑÑÐ¸Ð¹ Ð½Ðµ Ð´Ð°ÑÑ ÑÑÐ°ÑÐ¸ÐºÐ°, Ð¾Ð½ Ð¿ÑÐ¾ÑÐ¸Ñ
    ÑÐ»ÐµÐ´ÑÑÑÐ¸Ð¹ Ð¿Ð¾ Ð¸Ð¼ÐµÐ½Ð¸. Ð¢Ð°Ðº Ð¿ÐµÑÐµÐ¶Ð¸Ð²Ð°ÐµÐ¼ Ð·Ð°ÑÐµÐ·Ð°Ð½Ð½ÑÐ¹ Ñ Ð¿ÑÐ¾Ð²Ð°Ð¹Ð´ÐµÑÐ° Ð¼Ð°ÑÑÑÑÑ.
    """
    token = request.query.get("device", "").strip()
    route = request.query.get("route", "").strip()
    if not token:
        return web.json_response({"ok": False, "error": "no device token"}, status=400)
    uid = uid_by_device(token)
    if not uid:
        return web.json_response({"ok": False, "error": "unknown device"}, status=404)
    u = get_user(uid)
    st, until = state_of(u)
    if st == "none":
        # ÐÐµÑÐ²Ð¸ÑÐ½ÑÐ¹ Ð´Ð¾ÑÑÑÐ¿ (bootstrap) Ð¿ÑÐ¾Ð´Ð»ÐµÐ²Ð°ÐµÐ¼: ÑÑÐ¾ ÑÐ¾Ñ Ð¶Ðµ ÐºÐ»Ð¸ÐµÐ½Ñ, ÑÑÐ¾ Ð² Ð¿ÑÐ¸Ð»Ð¾Ð¶ÐµÐ½Ð¸Ð¸.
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
                              "until": until, "uid": uid,
                              "days": max(0, (until - int(time.time())) // 86400),
                              "plan": plan_of(uid),
                              "ping": route_ping(server),
                              "device": token,
                              "uuid": u["uuid"]})

async def payments_history_api(request):
    """GET /api/payments/history?device=<token> â Ð¸ÑÑÐ¾ÑÐ¸Ñ Ð¿Ð»Ð°ÑÐµÐ¶ÐµÐ¹ Ð¿Ð¾Ð»ÑÐ·Ð¾Ð²Ð°ÑÐµÐ»Ñ."""
    token = request.query.get("device", "").strip()
    uid = uid_by_device(token)
    if not uid:
        return web.json_response({"ok": False, "error": "unknown device"}, status=404)
    with db() as c:
        rows = c.execute("SELECT plan, stars, ts, status FROM payments WHERE uid=? ORDER BY id DESC LIMIT 50", (uid,)).fetchall()
    out = [{"plan": r["plan"], "stars": r["stars"], "ts": r["ts"], "status": r["status"]} for r in rows]
    return web.json_response({"ok": True, "payments": out})

async def member_check_api(request):
    """ÐÑÐ¾Ð²ÐµÑÐºÐ° Ð¿Ð¾Ð´Ð¿Ð¸ÑÐºÐ¸ Ð¿Ð¾Ð»ÑÐ·Ð¾Ð²Ð°ÑÐµÐ»Ñ Ð½Ð° ÐºÐ°Ð½Ð°Ð»Ñ ÑÐµÑÐ²Ð¸ÑÐ° (Ð´Ð»Ñ Ð±Ð¾Ð½ÑÑÐ° Ð² ÐÐÐÐ¢ÐÐÐ¡Ð¢).

    GET /api/member/check?uid=<telegram_id> â Ð¿Ð¾Ð´Ð¿Ð¸ÑÐ°Ð½ Ð»Ð¸ Ð¿Ð¾Ð»ÑÐ·Ð¾Ð²Ð°ÑÐµÐ»Ñ ÑÐ¾ÑÑ Ð±Ñ Ð½Ð° Ð¾Ð´Ð¸Ð½ ÐºÐ°Ð½Ð°Ð».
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
    """ÐÐ¸Ð°Ð³Ð½Ð¾ÑÑÐ¸ÐºÐ° Ð½Ð¾Ð´: Ð³Ð´Ðµ ÑÐ°Ð±Ð¾ÑÐ¸Ð¹ ÐºÐ¾Ð½ÑÐ¸Ð³ Xray Ð¸ ÐµÑÑÑ Ð»Ð¸ ÑÐ°Ð¼ ÐºÐ»Ð¸ÐµÐ½Ñ (ops)."""
    if not admin_ok(request):
        return web.json_response({"error": "forbidden"}, status=403)
    try:
        return web.json_response({"ok": True, "diag": await xray_admin.node_diag()})
    except Exception as e:
        return web.json_response({"ok": False, "error": str(e)[:300]}, status=500)


def app_version_api(request):
    """Ð¢ÐµÐºÑÑÐ°Ñ Ð²ÐµÑÑÐ¸Ñ Android-ÐºÐ»Ð¸ÐµÐ½ÑÐ°: ÐºÐ»Ð¸ÐµÐ½Ñ ÑÐ¿ÑÐ°ÑÐ¸Ð²Ð°ÐµÑ Ð¾Ð±Ð½Ð¾Ð²Ð»ÐµÐ½Ð¸Ðµ Ð¿Ð¾ ÑÑÐ¾Ð¼Ñ Ð°Ð´ÑÐµÑÑ."""
    return web.json_response({
        "ok": True,
        "version_code": APK_VERSION_CODE,
        "version_name": APK_VERSION,
        "url": APK_URL,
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
    """ÐÐ´Ð¸Ð½ Ð¿ÑÐ¾ÑÐ¾Ð´: ÑÐ±ÑÐ°ÑÑ Ñ Ð½Ð¾Ð´ ÐºÐ»Ð¸ÐµÐ½ÑÐ¾Ð², Ñ ÐºÐ¾ÑÐ¾ÑÑÑ Ð¸ÑÑÑÐº Ð´Ð¾ÑÑÑÐ¿."""
    now = int(time.time())
    with db() as c:
        # ÐºÐ»Ð¸ÐµÐ½Ñ ÑÐ½Ð¾ÑÐ¸Ð¼ ÑÐ¾Ð»ÑÐºÐ¾ ÐºÐ¾Ð³Ð´Ð° Ð¸ÑÑÑÐº Ð ÑÑÐ¸Ð°Ð», Ð Ð¿Ð¾Ð´Ð¿Ð¸ÑÐºÐ°.
        # Ð£ÑÐ»Ð¾Ð²Ð¸Ðµ OR ÑÐ½Ð¾ÑÐ¸Ð»Ð¾ Ð±Ñ ÐºÐ»Ð¸ÐµÐ½ÑÐ° Ñ Ð¾Ð¿Ð»Ð°ÑÐ¸Ð²ÑÐ¸Ñ, Ñ ÐºÐ¾ÑÐ¾ÑÑÑ Ð¸ÑÑÑÐº ÑÑÐ¸Ð°Ð».
        rows = c.execute(
            "SELECT uid, uuid FROM users WHERE uuid!='' AND provisioned=1 "
            "AND (sub_until<=0 OR sub_until<?) AND (trial_until<=0 OR trial_until<?)",
            (now, now)).fetchall()
    CLEANUP_STATE["checked"] = len(rows)
    # ÑÐ¸ÑÐ¾ÑÑ: ÐºÐ»Ð¸ÐµÐ½ÑÑ Ð½Ð° Ð½Ð¾Ð´Ð°Ñ, ÐºÐ¾ÑÐ¾ÑÑÑ Ð±Ð¾Ð»ÑÑÐµ Ð½ÐµÑ Ð² ÐÐ (ÑÐµÑÑÑ, ÑÑÑÐ½ÑÐµ ÑÐ´Ð°Ð»ÐµÐ½Ð¸Ñ)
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
    for r in rows:
        ok = await xray_admin.del_client(r["uuid"])
        if ok:
            set_user(r["uid"], provisioned=0)
            CLEANUP_STATE["removed"] += 1
            log.info("cleanup uid=%s uuid=%s", r["uid"], r["uuid"])
    # Ð¢ÐµÑÑÐ¾Ð²ÑÐµ Ð·Ð°Ð¿Ð¸ÑÐ¸ (uid <= 0) â Ð¾Ñ Ð½Ð¸Ñ ÑÐ»Ð¸ ÑÐ²ÐµÐ´Ð¾Ð¼Ð»ÐµÐ½Ð¸Ñ Ñ "chat not found".
    try:
        with db() as c:
            n = c.execute("DELETE FROM users WHERE uid <= 0").rowcount
            if n:
                log.info("test users purged: %s", n)
    except Exception as e:
        log.warning("test user purge failed: %s", e)
    return len(rows)


async def cleanup_loop():
    """ÐÐµÑÐ²ÑÐ¹ Ð¿ÑÐ¾ÑÐ¾Ð´ â ÑÑÐ°Ð·Ñ Ð¿ÑÐ¸ ÑÑÐ°ÑÑÐµ, Ð´Ð°Ð»ÑÑÐµ ÑÐ°Ð· Ð² ÑÐ°Ñ."""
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


# ---------------- ÐÐ¸Ð²Ð¾Ð¹ failover Ð¼Ð°ÑÑÑÑÑÐ¾Ð² ----------------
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

# ---------------- ÐÐ¸Ð´Ð¶ÐµÑ ÑÑÐ°ÑÑÑÐ° ----------------
WIDGET_HTML = """<!doctype html><html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Ð¡ÑÐ°ÑÑÑ ÑÐµÑÐ²Ð¸ÑÐ°</title>
<style>body{margin:0;font:14px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;
background:transparent;color:#111}
.card{padding:14px 16px;border:1px solid #e3e6ea;border-radius:12px;background:#fff}
h3{margin:0 0 8px;font-size:14px;font-weight:600}
.ok{color:#137333;font-weight:600}.bad{color:#b3261e;font-weight:600}
ul{margin:8px 0 0;padding-left:18px}li{margin:2px 0}
.small{color:#5f6368;font-size:12px;margin-top:8px}
a{color:#1a73e8}</style></head><body>
<div class="card" id="c">ÐÐ°Ð³ÑÑÐ·ÐºÐ°â¦</div>
<script>
fetch("__API__/api/nodes").then(r=>r.json()).then(d=>{
  var t=d.transports_live||{},live=d.routes_live,total=d.routes_total;
  var s='<h3>Ð¡ÑÐ°ÑÑÑ ÑÐµÑÐ²Ð¸ÑÐ°</h3>';
  s+='<div class="'+(live>0?'ok':'bad')+'">ÐÐ°ÑÑÑÑÑÐ¾Ð² Ð² ÑÐ°Ð±Ð¾ÑÐµ: '+live+' Ð¸Ð· '+total+'</div>';
  s+='<ul>';
  for(var k in t){s+='<li>'+k.toUpperCase()+' â '+t[k]+'</li>';}
  s+='</ul><div class="small">ÐÐ±Ð½Ð¾Ð²Ð»ÐµÐ½Ð¾ Ð°Ð²ÑÐ¾Ð¼Ð°ÑÐ¸ÑÐµÑÐºÐ¸</div>';
  document.getElementById('c').innerHTML=s;
}).catch(function(){document.getElementById('c').innerHTML='<div class="bad">Ð¡ÑÐ°ÑÑÑ Ð²ÑÐµÐ¼ÐµÐ½Ð½Ð¾ Ð½ÐµÐ´Ð¾ÑÑÑÐ¿ÐµÐ½</div>';});
</script></body></html>"""


async def widget_page(request):
    """ÐÐ¸Ð´Ð¶ÐµÑ ÑÑÐ°ÑÑÑÐ° Ð´Ð»Ñ Ð²ÑÑÑÐ°Ð¸Ð²Ð°Ð½Ð¸Ñ Ð½Ð° ÑÑÐ¾ÑÐ¾Ð½Ð½Ð¸Ðµ ÑÐ°Ð¹ÑÑ (ÐµÑÑÐµÑÑÐ²ÐµÐ½Ð½ÑÐµ Ð±ÑÐº-Ð»Ð¸Ð½ÐºÐ¸)."""
    api = str(request.url.with_query(None)).rsplit("/", 1)[0]
    html = WIDGET_HTML.replace("__API__", api)
    return web.Response(text=html, content_type="text/html")


async def status_page(request):
    """Ð¡ÑÐ°ÑÑÑ Ð¼Ð°ÑÑÑÑÑÐ¾Ð².

    Ð Ð°Ð½ÑÑÐµ ÑÑÐ¸ÑÐ°Ð»Ð¸ÑÑ ÑÐ¾Ð»ÑÐºÐ¾ ÑÐ·Ð»Ñ, Ð¿Ð¾Ð¿Ð°Ð²ÑÐ¸Ðµ Ð² ROUTE_HEALTH, Ð¸Ð·-Ð·Ð° ÑÐµÐ³Ð¾ /status
    Ð¸ Ð²Ð¸Ð´Ð¶ÐµÑ Ð¼Ð¾Ð³Ð»Ð¸ Ð¿Ð¾ÐºÐ°Ð·ÑÐ²Ð°ÑÑ ÑÐ°Ð·Ð½ÑÐµ ÑÐ¸ÑÐ»Ð° Ñ /api/nodes. Ð¢ÐµÐ¿ÐµÑÑ Ð¸ÑÑÐ¾ÑÐ½Ð¸Ðº Ð¾Ð´Ð¸Ð½:
    Ð²ÑÐµ Ð¼Ð°ÑÑÑÑÑÑ Ð¸Ð· ÐºÐ¾Ð½ÑÐ¸Ð³ÑÑÐ°ÑÐ¸Ð¸, Ð¶Ð¸Ð²Ð¾ÑÑÑ â Ð¸Ð· ÑÐ²ÐµÐ¶ÐµÐ¹ Ð¿ÑÐ¾Ð²ÐµÑÐºÐ¸.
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

# ---------------- ÐÐ¾Ð½Ð¸ÑÐ¾ÑÐ¸Ð½Ð³ ----------------
WATCH_HOST = os.getenv("WATCH_HOST", "")     # Ð¾Ð¿ÑÐ¸Ð¾Ð½Ð°Ð»ÑÐ½ÑÐ¹ Ð²Ð½ÐµÑÐ½Ð¸Ð¹ host; Ð¾ÑÐ½Ð¾Ð²Ð½Ð°Ñ Ð¿ÑÐ¾Ð²ÐµÑÐºÐ° Ð²ÑÐµÐ³Ð´Ð° Ð»Ð¾ÐºÐ°Ð»ÑÐ½Ð°Ñ
WATCH_INTERVAL = int(os.getenv("WATCH_INTERVAL", "300"))
WATCH_STATE = {"last_ok": 0, "last_error": "", "fails": 0, "checks": 0}


_session = None


def _get_session():
    global _session
    if _session is None or _session.closed:
        _session = aiohttp_session.ClientSession()
    return _session


async def _watch_once():
    """ÐÑÐ¾Ð²ÐµÑÐ¸ÑÑ, ÑÑÐ¾ ÑÐ°Ð¹Ñ Ð¸ ÐºÐ»ÑÑÐµÐ²ÑÐµ ÑÐ½Ð´Ð¿Ð¾Ð¸Ð½ÑÑ Ð¾ÑÐ²ÐµÑÐ°ÑÑ."""
    # ÐÐ½ÑÑÑÐµÐ½Ð½Ð¸Ð¹ watchdog Ð¿ÑÐ¾Ð²ÐµÑÑÐµÑ ÑÐ°Ð¼ Ð¿ÑÐ¾ÑÐµÑÑ ÑÐµÑÐµÐ· localhost. ÐÑÐ¾Ð²ÐµÑÐºÐ° Ð¿ÑÐ±Ð»Ð¸ÑÐ½Ð¾Ð³Ð¾
    # Ð´Ð¾Ð¼ÐµÐ½Ð° Ð¿ÑÐ¸ ÑÐµÑÑÐ°ÑÑÐµ Railway Ð´Ð°Ð²Ð°Ð»Ð° Ð»Ð¾Ð¶Ð½ÑÐ¹ 502 Ð¸ Ð¼Ð¾Ð³Ð»Ð° ÑÑÐµÐ²Ð¾Ð¶Ð¸ÑÑ Ð°Ð´Ð¼Ð¸Ð½Ð¸ÑÑÑÐ°ÑÐ¾ÑÐ°.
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
        # ÑÑÐ¸ Ð¿ÑÐ¾Ð²Ð°Ð»Ð° Ð¿Ð¾Ð´ÑÑÐ´ â Ð¿Ð¸ÑÐµÐ¼ Ð°Ð´Ð¼Ð¸Ð½Ñ
        if WATCH_STATE["fails"] == 3 and BOT_TOKEN and ADMIN_ID:
            try:
                bot = Bot(token=BOT_TOKEN)
                await bot.send_message(
                    ADMIN_ID,
                    "\u26a0\ufe0f VPN-Ð±Ð¾Ñ Ð½Ðµ Ð¾ÑÐ²ÐµÑÐ°ÐµÑ 3 Ð¿ÑÐ¾Ð²ÐµÑÐºÐ¸ Ð¿Ð¾Ð´ÑÑÐ´.\n"
                    f"ÐÑÐ¸Ð±ÐºÐ°: {WATCH_STATE['last_error']}")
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


# ---------------- Mini App: Ð¿Ð¾Ð´ÐºÐ»ÑÑÐµÐ½Ð¸Ðµ Ðº Telegram ----------------
GUIDE_VERSION = "1.0.12"
GUIDE_HTML = ("<b>ð¡ ÐÐ°ÑÐ¸ÑÑÐ½Ð½ÑÐ¹ Ð´Ð¾ÑÑÑÐ¿ â Ð¿Ð¾Ð´ÐºÐ»ÑÑÐµÐ½Ð¸Ðµ</b>\n\n"
"<b>Android</b>\n"
f"1ï¸â£ Ð¡ÐºÐ°ÑÐ°Ð¹ÑÐµ Ð½Ð°Ñ ÐºÐ»Ð¸ÐµÐ½Ñ: https://{SUB_HOST}/download\n"
"2ï¸â£ Ð Ð±Ð¾ÑÐµ Ð¾ÑÐºÑÐ¾Ð¹ÑÐµ /device Ð¸ Ð½Ð°Ð¶Ð¼Ð¸ÑÐµ Â«ÐÑÐºÑÑÑÑ Ð¸ Ð¿ÑÐ¸Ð²ÑÐ·Ð°ÑÑÂ».\n"
"3ï¸â£ Ð Ð¿ÑÐ¸Ð»Ð¾Ð¶ÐµÐ½Ð¸Ð¸ Ð½Ð°Ð¶Ð¼Ð¸ÑÐµ Ð±Ð¾Ð»ÑÑÑÑ ÐºÐ½Ð¾Ð¿ÐºÑ Ð¿Ð¾Ð´ÐºÐ»ÑÑÐµÐ½Ð¸Ñ Ð¸ ÑÐ°Ð·ÑÐµÑÐ¸ÑÐµ Android ÑÐ¾Ð·Ð´Ð°ÑÑ VPN.\n\n"
"ÐÐ»Ð¸ÐµÐ½Ñ Ð¿Ð¾Ð»ÑÑÐ°ÐµÑ ÑÐ¿Ð¸ÑÐ¾Ðº Ð¼Ð°ÑÑÑÑÑÐ¾Ð² (Reality Ð¸ XHTTP) Ð¸ ÑÐ°Ð¼ Ð¿ÐµÑÐµÐºÐ»ÑÑÐ°ÐµÑÑÑ Ð½Ð° ÑÐ¾Ñ, ÐºÐ¾ÑÐ¾ÑÑÐ¹ Ð¾ÑÐ²ÐµÑÐ°ÐµÑ: "
"ÐµÑÐ»Ð¸ Ð²ÑÐ±ÑÐ°Ð½Ð½ÑÐ¹ Ð¼Ð°ÑÑÑÑÑ Ð½Ðµ Ð´Ð°ÑÑ ÑÑÐ°ÑÐ¸Ðº, Ð¿ÑÐ¸Ð»Ð¾Ð¶ÐµÐ½Ð¸Ðµ Ð°Ð²ÑÐ¾Ð¼Ð°ÑÐ¸ÑÐµÑÐºÐ¸ Ð±ÐµÑÑÑ ÑÐ»ÐµÐ´ÑÑÑÐ¸Ð¹. "
"ÐÐµÑÐµÐºÐ»ÑÑÐ°ÑÑ ÑÐµÑÐ²ÐµÑ Ð²ÑÑÑÐ½ÑÑ Ð¾Ð±ÑÑÐ½Ð¾ Ð½Ðµ ÑÑÐµÐ±ÑÐµÑÑÑ.\n\n"
"Ð¡ÐµÑÐ²Ð¸Ñ Ð´Ð°ÑÑ Ð·Ð°ÑÐ¸ÑÑÐ½Ð½ÑÐ¹ ÐºÐ°Ð½Ð°Ð» Ð´Ð¾ Ð½Ð°ÑÐ¸Ñ ÑÐµÑÐ²ÐµÑÐ¾Ð². ÐÐ½ Ð½Ðµ ÑÑÐ¸Ð»Ð¸Ð²Ð°ÐµÑ ÑÐ°Ð´Ð¸Ð¾ÑÐ¸Ð³Ð½Ð°Ð» Ð¸ Ð½Ðµ ÑÐ°Ð±Ð¾ÑÐ°ÐµÑ, "
"ÐµÑÐ»Ð¸ Ð¼Ð¾Ð±Ð¸Ð»ÑÐ½Ð°Ñ ÑÐµÑÑ ÑÐ°Ð¼Ð° Ð½ÐµÐ´Ð¾ÑÑÑÐ¿Ð½Ð°.\n\n"
"<b>iPhone Ð¸ Ð´ÑÑÐ³Ð¸Ðµ ÑÑÑÑÐ¾Ð¹ÑÑÐ²Ð°</b>\n"
f"ÐÑÐºÑÐ¾Ð¹ÑÐµ ÑÑÑÐ°Ð½Ð¸ÑÑ https://{SUB_HOST}/open-client Ð¸ Ð²ÑÐ±ÐµÑÐ¸ÑÐµ ÑÐ¾Ð²Ð¼ÐµÑÑÐ¸Ð¼Ð¾Ðµ Ð¿ÑÐ¸Ð»Ð¾Ð¶ÐµÐ½Ð¸Ðµ.\n\n"
"ÐÑÐ»Ð¸ ÑÐ¶Ðµ Ð²ÐºÐ»ÑÑÑÐ½ Proton VPN Ð¸Ð»Ð¸ Ð´ÑÑÐ³Ð¾Ð¹ VPN, Android Ð¿Ð¾Ð¿ÑÐ¾ÑÐ¸Ñ Ð¾ÑÐºÐ»ÑÑÐ¸ÑÑ ÐµÐ³Ð¾: Ð¾Ð´Ð½Ð¾Ð²ÑÐµÐ¼ÐµÐ½Ð½Ð¾ ÑÐ°Ð±Ð¾ÑÐ°ÐµÑ ÑÐ¾Ð»ÑÐºÐ¾ Ð¾Ð´Ð¸Ð½ VPN.\n\n"
"ÐÐ¿Ð»Ð°ÑÐ° â Telegram Stars. Ð¡Ð¾ÑÑÐ¾ÑÐ½Ð¸Ðµ ÑÐµÑÐ²ÐµÑÐ¾Ð²: /status")

async def publish_guide_once(bot: Bot):
    """ÐÑÐ±Ð»Ð¸ÐºÑÐµÑ Ð¸Ð½ÑÑÑÑÐºÑÐ¸Ñ Ð¿Ð¾Ð´ÐºÐ»ÑÑÐµÐ½Ð¸Ñ Ð² ÐºÐ°Ð½Ð°Ð» Ð¾Ð´Ð¸Ð½ ÑÐ°Ð· (Ð¾ÑÐ¼ÐµÑÐºÐ° Ð² ÐÐ)."""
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

# ---------------- ÐÐ¾Ð½ÑÐµÐ½Ñ-Ð¼Ð°ÑÐ¸Ð½Ð° ----------------
PROMO_TICK = int(os.getenv("PROMO_TICK", "300"))          # ÐºÐ°Ðº ÑÐ°ÑÑÐ¾ Ð¿ÑÐ¾Ð²ÐµÑÑÑÑ Ð¾ÑÐµÑÐµÐ´Ñ, ÑÐµÐº
STATUS_TICK = int(os.getenv("STATUS_TICK", "86400"))       # Ð¸Ð½ÑÐµÑÐ²Ð°Ð» ÑÑÐ°ÑÑÑ-Ð¿Ð¾ÑÑÐ°, ÑÐµÐº
# Ð¡Ð²Ð¾Ð¸ ÐºÐ°Ð½Ð°Ð»Ñ Ð¿Ð¾ÐºÐ° Ð±ÐµÐ· Ð¿Ð¾Ð´Ð¿Ð¸ÑÑÐ¸ÐºÐ¾Ð²: Ð°Ð²ÑÐ¾Ð¿Ð¾ÑÑÐ¸Ð½Ð³ Ð² Ð½Ð¸Ñ Ð¿Ð¾ ÑÐ¼Ð¾Ð»ÑÐ°Ð½Ð¸Ñ Ð²ÑÐºÐ»ÑÑÐµÐ½.
# ÐÑÐ½Ð¾Ð²Ð½Ð¾Ð¹ ÐºÐ°Ð½Ð°Ð» Ð¿ÑÐ¸Ð²Ð»ÐµÑÐµÐ½Ð¸Ñ â Ð²Ð½ÐµÑÐ½Ð¸Ðµ Ð¿Ð»Ð¾ÑÐ°Ð´ÐºÐ¸ (ÑÐ¼. external.py).
OWN_CHANNEL_POSTS = os.getenv("OWN_CHANNEL_POSTS", "0") == "1"
CONTENT_SEED = os.getenv("CONTENT_SEED", "0") == "1"
STATUS_LAST = {"ts": 0}


def status_post_text():
    """Ð¡Ð¾Ð±Ð¸ÑÐ°ÐµÑ ÑÑÐ°ÑÑÑ-Ð¿Ð¾ÑÑ Ð¸Ð· Ð¶Ð¸Ð²ÑÑ Ð´Ð°Ð½Ð½ÑÑ Ð¼Ð°ÑÑÑÑÑÐ¾Ð²."""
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
            parts.append("%s â %d" % (t.upper() if t != "mtproto" else "MTProto", by_type[t]))
    lat = []
    for x in rows:
        ms = x.get("ms") or x.get("latency")
        if x.get("ok") and isinstance(ms, (int, float)):
            lat.append(ms)
    lat_line = ""
    if lat:
        lat_line = "\nÐÐ°Ð´ÐµÑÐ¶ÐºÐ° Ð´Ð¾ Ð±Ð»Ð¸Ð¶Ð°Ð¹ÑÐµÐ¹ Ð½Ð¾Ð´Ñ: %d Ð¼Ñ" % min(lat)
    stamp = time.strftime("%d.%m, %H:%M", time.localtime())
    return ("<b>ð¡ Ð¡ÑÐ°ÑÑÑ Ð½Ð° %s ÐÐ¡Ð</b>\n"
            "ÐÐ°ÑÑÑÑÑÐ¾Ð² Ð² ÑÐ°Ð±Ð¾ÑÐµ: %d Ð¸Ð· %d\n"
            "%s%s\n"
            "ÐÐ»Ð¸ÐµÐ½Ñ v%s Â· Ð¿Ð¾Ð´Ð¿Ð¸ÑÐºÐ° Ð¾Ð±Ð½Ð¾Ð²Ð»ÑÐµÑÑÑ Ð°Ð²ÑÐ¾Ð¼Ð°ÑÐ¸ÑÐµÑÐºÐ¸\n\n"
            "ÐÐ°Ð½Ð°Ð»: @zashishchenny_dostup_official") % (
                stamp, live, len(rows), ", ".join(parts), lat_line, APK_VERSION)


async def publish_queued_posts(bot: Bot):
    """ÐÑÐ±Ð»Ð¸ÐºÑÐµÑ Ð¿Ð¾ÑÑÑ, Ñ ÐºÐ¾ÑÐ¾ÑÑÑ Ð½Ð°ÑÑÑÐ¿Ð¸Ð»Ð¾ Ð²ÑÐµÐ¼Ñ. ÐÑÐ¾Ð²ÐµÑÐºÐ° ÑÑÐ¾Ð¿-Ð»Ð¸ÑÑÐ° Ð¾Ð±ÑÐ·Ð°ÑÐµÐ»ÑÐ½Ð°."""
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
    """ÐÐ¶ÐµÐ´Ð½ÐµÐ²Ð½ÑÐ¹ ÑÑÐ°ÑÑÑ-Ð¿Ð¾ÑÑ Ð² Ð¸Ð½Ð¶ÐµÐ½ÐµÑÐ½ÑÐ¹ ÐºÐ°Ð½Ð°Ð»."""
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
    """ÐÐ´Ð¸Ð½ÑÐ¹ ÑÐ¸ÐºÐ» ÐºÐ¾Ð½ÑÐµÐ½Ñ-Ð¼Ð°ÑÐ¸Ð½Ñ: Ð¾ÑÐµÑÐµÐ´Ñ Ð¿Ð¾ÑÑÐ¾Ð² + ÐµÐ¶ÐµÐ´Ð½ÐµÐ²Ð½ÑÐ¹ ÑÑÐ°ÑÑÑ."""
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
    """Ð ÐµÐ³Ð¸ÑÑÑÐ¸ÑÑÐµÐ¼ Mini App: ÐºÐ½Ð¾Ð¿ÐºÐ° Ð¼ÐµÐ½Ñ Ð¸ ÐºÐ¾Ð¼Ð°Ð½Ð´Ð° /app Ð¾ÑÐºÑÑÐ²Ð°ÑÑ ÑÐ°ÑÐ¸ÑÑ."""
    url = f"https://{SUB_HOST}/app"
    try:
        await bot.set_chat_menu_button(menu_button=MenuButtonWebApp(text="Ð¢Ð°ÑÐ¸ÑÑ", web_app=WebAppInfo(url=url)))
        log.info("menu button set: %s", url)
    except Exception as e:
        log.warning("menu button failed: %s", e)
    cmds = [
        BotCommand(command="start", description="ÐÐ¾Ð¿ÑÐ¾Ð±Ð¾Ð²Ð°ÑÑ"),
        BotCommand(command="app", description="Ð¢Ð°ÑÐ¸ÑÑ Ð¸ Ð¾Ð¿Ð»Ð°ÑÐ°"),
        BotCommand(command="my", description="ÐÐ¾Ñ Ð¿Ð¾Ð´Ð¿Ð¸ÑÐºÐ°"),
        BotCommand(command="device", description="Ð¡ÐºÐ°ÑÐ°ÑÑ Ð¸ Ð¿ÑÐ¸Ð²ÑÐ·Ð°ÑÑ Android-ÐºÐ»Ð¸ÐµÐ½Ñ"),
        BotCommand(command="speed", description="ÐÐ°Ð¼ÐµÑÐ¸ÑÑ ÑÐºÐ¾ÑÐ¾ÑÑÑ"),
        BotCommand(command="node", description="ÐÑÐ±ÑÐ°ÑÑ ÑÐµÑÐ²ÐµÑ"),
        BotCommand(command="status", description="Ð¡ÑÐ°ÑÑÑ ÑÐµÑÐ²ÐµÑÐ¾Ð²"),
        BotCommand(command="post", description="ÐÐ¿ÑÐ±Ð»Ð¸ÐºÐ¾Ð²Ð°ÑÑ Ð² ÐºÐ°Ð½Ð°Ð»"),
        BotCommand(command="ref", description="ÐÑÐ¸Ð³Ð»Ð°ÑÐ¸ÑÑ Ð´ÑÑÐ³Ð°"),
        BotCommand(command="mira", description="ÐÐ¾Ð½ÑÑ ÑÐµÑÐµÐ· Mira"),
        BotCommand(command="faq", description="ÐÐ¾Ð¿ÑÐ¾ÑÑ"),
        BotCommand(command="support", description="ÐÐ¾Ð´Ð´ÐµÑÐ¶ÐºÐ°"),
    ]
    try:
        await bot.set_my_commands(cmds)
        log.info("bot commands registered: %s", [c.command for c in cmds])
    except Exception as e:
        log.warning("set commands failed: %s", e)


NOTIFIED = set()  # uid -> Ð¾ÑÐ¼ÐµÑÐºÐ° Ð¾ Ð¿Ð¾ÑÐ»ÐµÐ´Ð½ÐµÐ¹ Ð¾ÑÐ¿ÑÐ°Ð²ÐºÐµ Ð½Ð°Ð¿Ð¾Ð¼Ð¸Ð½Ð°Ð½Ð¸Ñ

async def notify_expiring(bot: Bot):
    """ÐÐ°Ð¿Ð¾Ð¼Ð¸Ð½Ð°Ð½Ð¸Ðµ Ð¾Ð± Ð¾ÐºÐ¾Ð½ÑÐ°Ð½Ð¸Ð¸ Ð¾Ð¿Ð»Ð°ÑÐµÐ½Ð½Ð¾Ð³Ð¾ Ð´Ð¾ÑÑÑÐ¿Ð° + Ð¿ÑÐµÐ´Ð»Ð¾Ð¶ÐµÐ½Ð¸Ðµ Ð¿ÑÐ¾Ð´Ð»Ð¸ÑÑ."""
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
                rows_kb.append([InlineKeyboardButton(text=f"{name} â {stars} â­",
                                                     callback_data=f"pay:{k}")])
            rows_kb.append([InlineKeyboardButton(text="ð¢ ÐÐ°Ð½Ð°Ð»", url=CHANNEL_URL)])
            await bot.send_message(uid, (
                "<b>ÐÐ¾ÑÑÑÐ¿ Ð·Ð°ÐºÐ°Ð½ÑÐ¸Ð²Ð°ÐµÑÑÑ</b>\n"
                f"ÐÑÑÐ°Ð»Ð¾ÑÑ {left} Ð´Ð½. (Ð´Ð¾ {time.strftime('%d.%m.%Y', time.localtime(r['sub_until']))}).\n\n"
                "ÐÑÐ¾Ð´Ð»Ð¸ÑÐµ Ð¿Ð¾Ð´Ð¿Ð¸ÑÐºÑ â Ð´Ð¾ÑÑÑÐ¿ Ð¸ Ð²ÑÐµ Ð¼Ð°ÑÑÑÑÑÑ Ð¾ÑÑÐ°Ð½ÑÑÑÑ Ð² ÑÐ¸Ð»Ðµ, "
                "Ð½Ð¾Ð²ÑÐ¹ Ð¿ÐµÑÐ¸Ð¾Ð´ Ð½Ð°ÑÐ½ÑÑÑÑ ÑÑÐ°Ð·Ñ Ð¿Ð¾ÑÐ»Ðµ Ð¾Ð¿Ð»Ð°ÑÑ."),
                parse_mode=ParseMode.HTML,
                reply_markup=InlineKeyboardMarkup(inline_keyboard=rows_kb))
            sent += 1
        except Exception as e:
            log.warning("expiry notify failed uid=%s: %s", uid, e)
    if sent:
        log.info("expiry notifications sent: %s", sent)


TRIAL_NOTIFIED = set()


async def notify_trial_expiring(bot: Bot):
    """ÐÐ°Ð¿Ð¾Ð¼Ð¸Ð½Ð°Ð½Ð¸Ðµ Ð·Ð° 2 ÑÐ°ÑÐ° Ð´Ð¾ ÐºÐ¾Ð½ÑÐ° Ð¿ÑÐ¾Ð±Ð½Ð¾Ð³Ð¾ Ð¿ÐµÑÐ¸Ð¾Ð´Ð° + Ð¿ÑÐµÐ´Ð»Ð¾Ð¶ÐµÐ½Ð¸Ðµ Ð¿ÑÐ¾Ð´Ð»Ð¸ÑÑ.
    Ð Ð°Ð½ÑÑÐµ Ð½Ð°Ð¿Ð¾Ð¼Ð¸Ð½Ð°Ð½Ð¸Ðµ Ð±ÑÐ»Ð¾ ÑÐ¾Ð»ÑÐºÐ¾ Ð´Ð»Ñ Ð¾Ð¿Ð»Ð°ÑÐµÐ½Ð½ÑÑ Ð¿Ð¾Ð´Ð¿Ð¸ÑÐ¾Ðº, Ð¿Ð¾ÑÑÐ¾Ð¼Ñ ÑÑÐ¸Ð°Ð»
    ÑÐ¸ÑÐ¾ Ð¸ÑÑÐµÐºÐ°Ð» Ð¸ Ð¿Ð¾Ð»ÑÐ·Ð¾Ð²Ð°ÑÐµÐ»Ñ ÑÑÐ¾Ð´Ð¸Ð» Ð±ÐµÐ· Ð¾Ð¿Ð»Ð°ÑÑ."""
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
                rows_kb.append([InlineKeyboardButton(text=f"{name} â {stars} â­",
                                                     callback_data=f"pay:{k}")])
            rows_kb.append([InlineKeyboardButton(text="ð ÐÑÑ +1 Ð´ÐµÐ½Ñ Ð¿Ð¾ ÑÑÑÐ»ÐºÐµ Ð´ÑÑÐ³Ñ",
                                                 url=f"https://t.me/{os.getenv('BOT_USERNAME','vpn_bot')}?start=ref_{uid}")])
            await bot.send_message(uid, (
                "<b>ÐÑÐ¾Ð±Ð½ÑÐ¹ Ð¿ÐµÑÐ¸Ð¾Ð´ Ð·Ð°ÐºÐ°Ð½ÑÐ¸Ð²Ð°ÐµÑÑÑ</b>\n"
                f"ÐÑÑÐ°Ð»Ð¾ÑÑ {left} Ð¼Ð¸Ð½. ÐÐ¾ÑÐ»Ðµ ÑÑÐ¾Ð³Ð¾ Ð¿Ð¾Ð´ÐºÐ»ÑÑÐµÐ½Ð¸Ðµ Ð¿ÐµÑÐµÑÑÐ°Ð½ÐµÑ ÑÐ°Ð±Ð¾ÑÐ°ÑÑ.\n\n"
                "ÐÑÐ¾Ð´Ð»Ð¸ÑÐµ Ð´Ð¾ÑÑÑÐ¿ â Ð²ÑÐµ Ð¼Ð°ÑÑÑÑÑÑ Ð¸ Ð¿Ð¾Ð´Ð¿Ð¸ÑÐºÐ° Ð¾ÑÑÐ°Ð½ÑÑÑÑ Ð² ÑÐ¸Ð»Ðµ."),
                parse_mode=ParseMode.HTML,
                reply_markup=InlineKeyboardMarkup(inline_keyboard=rows_kb))
            sent += 1
        except Exception as e:
            log.warning("trial notify failed uid=%s: %s", uid, e)
    if sent:
        log.info("trial expiry notifications sent: %s", sent)


async def notify_trial_expired(bot: Bot):
    """Ð¡Ð¾Ð¾Ð±ÑÐµÐ½Ð¸Ðµ Ð¿Ð¾ÑÐ»Ðµ Ð¾ÐºÐ¾Ð½ÑÐ°Ð½Ð¸Ñ ÑÑÐ¸Ð°Ð»Ð°: ÑÑÐ¾ Ð¿ÑÐ¾Ð¸Ð·Ð¾ÑÐ»Ð¾ Ð¸ ÐºÐ°Ðº Ð²ÐµÑÐ½ÑÑÑÑÑ."""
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
            rows_kb = [[InlineKeyboardButton(text=f"{name} â {stars} â­", callback_data=f"pay:{k}")]
                       for k, (stars, days, name) in PLANS.items()]
            rows_kb.append([InlineKeyboardButton(text="ð ÐÐ¾Ð´Ð´ÐµÑÐ¶ÐºÐ°", callback_data="support")])
            await bot.send_message(r["uid"], (
                "<b>ÐÑÐ¾Ð±Ð½ÑÐ¹ Ð¿ÐµÑÐ¸Ð¾Ð´ Ð·Ð°Ð²ÐµÑÑÑÐ½</b>\n\n"
                "ÐÐ¾Ð´ÐºÐ»ÑÑÐµÐ½Ð¸Ðµ Ð¾ÑÐºÐ»ÑÑÐµÐ½Ð¾ â ÑÑÐ¾ Ð½Ðµ Ð¿Ð¾Ð»Ð¾Ð¼ÐºÐ°. ÐÑÐ¾Ð´Ð»Ð¸ÑÐµ Ð´Ð¾ÑÑÑÐ¿, Ð¸ Ð²ÑÑ "
                "Ð·Ð°ÑÐ°Ð±Ð¾ÑÐ°ÐµÑ Ð±ÐµÐ· Ð¿ÐµÑÐµÑÑÑÐ°Ð½Ð¾Ð²ÐºÐ¸: Ð¿Ð¾Ð´Ð¿Ð¸ÑÐºÐ° Ð¸ Ð¼Ð°ÑÑÑÑÑÑ ÑÐµ Ð¶Ðµ ÑÐ°Ð¼ÑÐµ.\n\n"
                "ÐÑÐ»Ð¸ ÑÑÐ¾-ÑÐ¾ Ð½Ðµ ÑÑÐ°Ð±Ð¾ÑÐ°ÐµÑ â Ð½Ð°Ð¿Ð¸ÑÐ¸ÑÐµ Ð² Ð¿Ð¾Ð´Ð´ÐµÑÐ¶ÐºÑ, ÑÐ°Ð·Ð±ÐµÑÑÐ¼ÑÑ."),
                parse_mode=ParseMode.HTML,
                reply_markup=InlineKeyboardMarkup(inline_keyboard=rows_kb))
        except Exception as e:
            log.warning("trial expired msg failed uid=%s: %s", r["uid"], e)


async def notify_loop(bot: Bot):
    """Ð Ð°Ð· Ð² 6 ÑÐ°ÑÐ¾Ð² Ð¿ÑÐ¾Ð²ÐµÑÑÐµÐ¼ Ð¾ÐºÐ¾Ð½ÑÐ°Ð½Ð¸Ðµ Ð´Ð¾ÑÑÑÐ¿Ð°."""
    while True:
        try:
            await notify_expiring(bot)
            await notify_trial_expiring(bot)
            await notify_trial_expired(bot)
        except Exception as e:
            log.warning("notify loop error: %s", e)
        await asyncio.sleep(1800)


async def daily_report(bot: Bot):
    """ÐÐ¶ÐµÐ´Ð½ÐµÐ²Ð½ÑÐ¹ Ð¾ÑÑÑÑ Ð°Ð´Ð¼Ð¸Ð½Ñ: Ð°Ð½Ð°Ð»Ð¸ÑÐ¸ÐºÐ° ÑÐµÑÐ²Ð¸ÑÐ°."""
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
                "<b>Ð¡Ð²Ð¾Ð´ÐºÐ° Ð·Ð° ÑÑÑÐºÐ¸</b>\n"
                f"ÐÐ¿Ð»Ð°Ñ: {paid['n']} Ð½Ð° {paid['s']} â­\n"
                f"ÐÐ¾Ð·Ð²ÑÐ°ÑÐ¾Ð²: {ref['n']} Ð½Ð° {ref['s']} â­\n"
                f"ÐÐºÑÐ¸Ð²Ð½ÑÑ Ð¿Ð¾Ð´Ð¿Ð¸ÑÐ¾Ðº: {active}\n"
                f"Ð¢ÑÐ¸Ð°Ð»Ð¾Ð² Ð²ÑÐ´Ð°Ð½Ð¾: {trials} (Ð²ÑÐµÐ³Ð¾ ÑÐ·ÐµÑÐ¾Ð²: {total_u})\n"
                f"ÐÐ¸Ð²ÑÑ Ð¼Ð°ÑÑÑÑÑÐ¾Ð²: {live}/{len(_load_nodes())}\n"
                f"ÐÐ½Ð°Ð»Ð¸ÑÐ¸ÐºÐ°: https://{SUB_HOST}/api/analytics"),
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
        log.warning("BOT_TOKEN empty â http only")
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
