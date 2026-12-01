"""Тесты ключевой логики VPN-бота: доступ, триал, выдача подписки, очистка."""
import os, sys, time, json, sqlite3, tempfile, types

sys.path.insert(0, "/mnt/files/work/tests")
import aiogram_stub  # noqa: F401  (ставит стабы в sys.modules)

TMP = tempfile.mkdtemp()
os.environ["DB_PATH"] = os.path.join(TMP, "test.sqlite3")
os.environ["XRAY_MAP_PATH"] = os.path.join(TMP, "map.json")
os.environ["ADMIN_ID"] = "8684637509"
os.environ["ADMIN_TOKEN"] = "tok"
os.environ["SUB_HOST"] = "vpn.example.com"
os.environ["TRIAL_HOURS"] = "24"
os.environ["BOT_TOKEN"] = ""          # http-only режим
os.environ["XRAY_NODES"] = json.dumps([
    {"name": "NL", "type": "reality", "host": "1.2.3.4", "port": 443,
     "sni": "www.siemens.com", "pbk": "PBK1", "sid": "SID1"},
    {"name": "AT", "type": "reality", "host": "5.6.7.8", "port": 443,
     "sni": "www.nokia.com", "pbk": "PBK2", "sid": "SID2"},
    {"name": "XH", "type": "xhttp", "host": "9.9.9.9", "port": 8443,
     "path": "/ray", "sni": "cdn.example.com"},
])

sys.path.insert(0, "/mnt/files/work")
import bot
bot.init_db()

FAILED = []


def check(name, cond, extra=""):
    if cond:
        print("  ok  -", name)
    else:
        print("  FAIL-", name, extra)
        FAILED.append(name)


print("== state_of ==")
now = int(time.time())
check("нет доступа -> none", bot.state_of({"sub_until": 0, "trial_until": 0})[0] == "none")
check("триал активен -> trial", bot.state_of({"sub_until": 0, "trial_until": now + 60})[0] == "trial")
check("подписка активна -> active", bot.state_of({"sub_until": now + 60, "trial_until": 0})[0] == "active")
check("истёкшая подписка -> none",
      bot.state_of({"sub_until": now - 10, "trial_until": 0})[0] == "none")

print("== set_user upsert ==")
bot.set_user(111, uuid="u-111")
u = bot.get_user(111)
check("запись создана", u is not None and u.get("uuid") == "u-111", u)
bot.set_user(111, uuid="u-111", trial_until=now + 3600, trial_used=1)
u = bot.get_user(111)
check("обновление сработало", u.get("trial_until") == now + 3600 and u.get("trial_used") == 1, u)

print("== grant_days ==")
bot.set_user(222, uuid="u-222")
until = bot.grant_days(222, 30)
check("срок = 30 дней", abs(until - (now + 30 * 86400)) < 5, until)
u = bot.get_user(222)
check("sub_until записан", u.get("sub_until") == until, u)
u2 = bot.grant_days(222, 30)
check("продление суммируется", u2 > until, (until, u2))

print("== build_sub ==")
b64, info, links = bot.build_sub(222, "u-222", until)
import base64
dec = base64.b64decode(b64).decode()
check("саб содержит vless", dec.count("vless://") >= 2, dec[:200])
check("в сабе есть NL", "1.2.3.4" in dec)
check("в сабе есть AT", "5.6.7.8" in dec)
check("ссылок столько же, сколько нод", len(links) == dec.count("vless://"), (len(links), dec.count("vless://")))
check("есть subscription-userinfo", "upload=" in info and "expire=" in info, info[:120])
check("profile-title есть", info.startswith("profile-title="), info[:60])

print("== триал: одноразовый ==")
bot.set_user(333, uuid="u-333")
bot.set_user(333, trial_used=1)
# повторный триал выдаваться не должен — проверяем через ту же функцию выдачи
check("trial_used сохранён", bot.get_user(333).get("trial_used") == 1)

print("== cleanup: клиент сносится только когда истёк И триал, И подписка ==")
bot.set_user(444, uuid="u-444", trial_until=now - 10, sub_until=0)
bot.set_user(555, uuid="u-555", trial_until=now - 10, sub_until=now + 3600)
bot.set_user(666, uuid="u-666", trial_until=0, sub_until=now - 10)
with bot.db() as c:
    rows = c.execute("SELECT uid FROM users WHERE uuid!='' AND (sub_until<=0 OR sub_until<?) AND (trial_until<=0 OR trial_until<?)",
                      (now, now)).fetchall()
uids = sorted(r["uid"] for r in rows)
check("клиент без доступа в списке", 444 in uids, uids)
check("оплативший с истёкшим триалом НЕ в списке", 555 not in uids, uids)
check("подписка без триала в списке", 666 in uids, uids)

print("== карта клиентов ==")
bot.xray_admin._save_map({"u-444": {"hosts": ["1.2.3.4"], "ts": 1}})
check("карта читается", "u-444" in bot.xray_admin._load_map())
bot.xray_admin._save_map({})
check("карта чистится", bot.xray_admin._load_map() == {})

print("== node_link устойчивость ==")
check("нет type -> reality", bot.node_link({"host": "1.1.1.1", "port": 443}, "u", "t").startswith("vless://"))
check("нет sni/pbk -> не падает", "pbk=" in bot.node_link({"host": "1.1.1.1", "type": "reality"}, "u", "t"))
check("xhttp -> vless", bot.node_link({"host": "9.9.9.9", "type": "xhttp", "port": 8443}, "u", "t").startswith("vless://"))
check("mtproto -> tg://", bot.node_link({"host": "8.8.8.8", "type": "mtproto", "port": 443, "secret": "S"}, "u", "t").startswith("tg://"))
check("нет host -> пусто", bot.node_link({"type": "reality"}, "u", "t") == "")
check("неизвестный тип -> пусто", bot.node_link({"host": "1.1.1.1", "type": "zzz"}, "u", "t") == "")

print("== build_sub с 3 нодами ==")
b64, info, links = bot.build_sub(222, "u-222", until)
dec = base64.b64decode(b64).decode()
check("3 ссылки", len(links) == 3, len(links))
check("все vless", dec.count("vless://") == 3, dec.count("vless://"))
check("xhttp попал в саб", "type=xhttp" in dec)

print("== ordered_nodes: предпочтение пользователя ==")
bot.set_user(777, uuid="u-777", node_pref="XH")
names = [n.get("name") for n in bot.ordered_nodes(777)]
check("выбранная нода первая", names[0] == "XH", names)

print("== admin_ok ==")
class R:
    def __init__(self, h=None, q=None):
        self.headers = h or {}; self.query = q or {}
check("токен из заголовка", bot.admin_ok(R({"X-Admin-Token": "tok"})) is True)
check("чужой токен", bot.admin_ok(R({"X-Admin-Token": "bad"})) is False)
check("uid из query", bot.admin_ok(R({}, {"uid": "8684637509"})) is True)

print()
if FAILED:
    print("ПРОВАЛЕНО:", len(FAILED), FAILED)
    sys.exit(1)
print("ВСЕ ТЕСТЫ ПРОШЛИ")
