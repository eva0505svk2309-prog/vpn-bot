"""Управление клиентами Xray на нодах по SSH.

Каждому пользователю — свой UUID в inbound'е. Бот добавляет клиента при
оплате/триале и убирает при истечении. Управление идёт через
/usr/local/bin/xray-adduser и xray-deluser на каждой ноде.
"""
import os, json, base64, logging, asyncio, tempfile, stat

log = logging.getLogger("vpn.xray")

SSH_KEY_B64 = os.getenv("SSH_KEY", "")
SSH_USER = os.getenv("SSH_USER", "root")
SSH_HOSTS = [h.strip() for h in os.getenv("SSH_HOSTS", "").split(",") if h.strip()]
SSH_TIMEOUT = int(os.getenv("SSH_TIMEOUT", "20"))
# Ноды, на которых клиент уже создан (uuid -> host)
MAP_PATH = os.getenv("XRAY_MAP_PATH", "xray_clients.json")

_clients = {}          # host -> paramiko client
_lock = asyncio.Lock()


def _keyfile():
    if not SSH_KEY_B64:
        return None
    fd, path = tempfile.mkstemp(prefix="vpnkey", suffix=".pem")
    with os.fdopen(fd, "wb") as f:
        f.write(base64.b64decode(SSH_KEY_B64))
    os.chmod(path, 0o600)
    return path


def _ssh(host):
    import paramiko
    if host in _clients:
        return _clients[host]
    path = _keyfile()
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(hostname=host, username=SSH_USER, key_filename=path,
              timeout=SSH_TIMEOUT, banner_timeout=SSH_TIMEOUT, auth_timeout=SSH_TIMEOUT)
    if path:
        try: os.unlink(path)
        except Exception: pass
    _clients[host] = c
    return c


async def _run(host, cmd):
    def _do():
        c = _ssh(host)
        _, out, err = c.exec_command(cmd, timeout=SSH_TIMEOUT + 10)
        return out.read().decode(errors="replace").strip(), err.read().decode(errors="replace").strip()
    try:
        return await asyncio.get_running_loop().run_in_executor(None, _do)
    except Exception:
        # соединение могло протухнуть — переподключаемся и пробуем один раз
        _clients.pop(host, None)
        return await asyncio.get_running_loop().run_in_executor(None, _do)


def _load_map():
    try:
        with open(MAP_PATH) as f:
            return json.load(f)
    except Exception:
        return {}


def _save_map(m):
    try:
        with open(MAP_PATH, "w") as f:
            json.dump(m, f, indent=2)
    except Exception as e:
        log.warning("map save failed: %s", e)


_CLIENT_SCRIPT_B64 = "aW1wb3J0IGpzb24sb3MscmUsc3VicHJvY2VzcyxzeXMsdGltZQp1dWlkPXN5cy5hcmd2WzFdCkFERCA9IHV1aWQgIT0gJy0nCm91dD17J3V1aWQnOnV1aWQsJ25vZGVzJzpbXSwnb2snOkZhbHNlfQpkZWYgZXgoY21kKToKICAgIHRyeToKICAgICAgICBwPXN1YnByb2Nlc3MucnVuKGNtZCxzaGVsbD1UcnVlLGNhcHR1cmVfb3V0cHV0PVRydWUsdGV4dD1UcnVlLHRpbWVvdXQ9NDUpCiAgICAgICAgcmV0dXJuIChwLnN0ZG91dCtwLnN0ZGVycikuc3RyaXAoKQogICAgZXhjZXB0IEV4Y2VwdGlvbiBhcyBlOgogICAgICAgIHJldHVybiAnRVJSICcrc3RyKGUpCmVzPWV4KCdzeXN0ZW1jdGwgc2hvdyAtcCBFeGVjU3RhcnQgeHJheScpCmNhbmRzPVtdCm09cmUuc2VhcmNoKHInY29uZmlnPShbXlxzO10rKScsZXMpIG9yIHJlLnNlYXJjaChyJy1jXHMrKFteXHM7XSspJyxlcykKaWYgbTogY2FuZHMuYXBwZW5kKG0uZ3JvdXAoMSkpCmZvciBwIGluIFsnL2V0Yy94cmF5L2NvbmZpZy5qc29uJywnL3Vzci9sb2NhbC9ldGMveHJheS9jb25maWcuanNvbiddOgogICAgaWYgb3MucGF0aC5leGlzdHMocCkgYW5kIHAgbm90IGluIGNhbmRzOiBjYW5kcy5hcHBlbmQocCkKZm9yIHAgaW4gY2FuZHM6CiAgICBpZiBub3Qgb3MucGF0aC5leGlzdHMocCk6IGNvbnRpbnVlCiAgICByZWM9eydwYXRoJzpwfQogICAgdHJ5OgogICAgICAgIGQ9anNvbi5sb2FkKG9wZW4ocCkpCiAgICBleGNlcHQgRXhjZXB0aW9uIGFzIGU6CiAgICAgICAgcmVjWydlcnInXT1zdHIoZSlbOjIwMF07IG91dFsnbm9kZXMnXS5hcHBlbmQocmVjKTsgY29udGludWUKICAgIGNoYW5nZWQ9RmFsc2UKICAgIGlmIEFERDoKICAgICAgICBmb3IgaSBpbiBkLmdldCgnaW5ib3VuZHMnLFtdKToKICAgICAgICAgICAgaWYgaS5nZXQoJ3Byb3RvY29sJykhPSd2bGVzcyc6IGNvbnRpbnVlCiAgICAgICAgICAgIGNsPWkuc2V0ZGVmYXVsdCgnc2V0dGluZ3MnLHt9KS5zZXRkZWZhdWx0KCdjbGllbnRzJyxbXSkKICAgICAgICAgICAgaWYgdXVpZCBub3QgaW4ge2MuZ2V0KCdpZCcpIGZvciBjIGluIGNsfToKICAgICAgICAgICAgICAgIGNsLmFwcGVuZCh7J2lkJzp1dWlkLCdmbG93JzoneHRscy1ycHJ4LXZpc2lvbicsJ2VtYWlsJzonemQnK3V1aWRbOjZdLCdsZXZlbCc6MH0pOyBjaGFuZ2VkPVRydWUKICAgIHByZXNlbnQ9YW55KHV1aWQgaW4ge2MuZ2V0KCdpZCcpIGZvciBjIGluIGkuZ2V0KCdzZXR0aW5ncycse30pLmdldCgnY2xpZW50cycsW10pfSBmb3IgaSBpbiBkLmdldCgnaW5ib3VuZHMnLFtdKSBpZiBpLmdldCgncHJvdG9jb2wnKT09J3ZsZXNzJykKICAgIGlmIGNoYW5nZWQ6CiAgICAgICAgdHJ5OgogICAgICAgICAgICB0bXA9cCsnLnpkLnRtcCc7IGpzb24uZHVtcChkLG9wZW4odG1wLCd3JyksaW5kZW50PTIpOyBvcy5yZXBsYWNlKHRtcCxwKQogICAgICAgICAgICBleCgnc3lzdGVtY3RsIHJlc3RhcnQgeHJheScpOyB0aW1lLnNsZWVwKDMpCiAgICAgICAgZXhjZXB0IEV4Y2VwdGlvbiBhcyBlOgogICAgICAgICAgICByZWNbJ2VyciddPXN0cihlKVs6MjAwXQogICAgdHJ5OgogICAgICAgIGQyPWpzb24ubG9hZChvcGVuKHApKQogICAgZXhjZXB0IEV4Y2VwdGlvbiBhcyBlOgogICAgICAgIGQyPXsnaW5ib3VuZHMnOltdfQogICAgaWRzPVtjLmdldCgnaWQnKSBmb3IgaSBpbiBkMi5nZXQoJ2luYm91bmRzJyxbXSkgaWYgaS5nZXQoJ3Byb3RvY29sJyk9PSd2bGVzcycgZm9yIGMgaW4gaS5nZXQoJ3NldHRpbmdzJyx7fSkuZ2V0KCdjbGllbnRzJyxbXSldCiAgICBzdD1leCgnc3lzdGVtY3RsIGlzLWFjdGl2ZSB4cmF5JykKICAgIHJlYy51cGRhdGUoeydjbGllbnRzJzpsZW4oaWRzKSwncHJlc2VudCc6cHJlc2VudCwnY2hhbmdlZCc6Y2hhbmdlZCwneHJheSc6c3QsJ2lkc19zYW1wbGUnOmlkc1s6Nl19KQogICAgaWYgbm90IHN0LmVuZHN3aXRoKCdhY3RpdmUnKToKICAgICAgICByZWNbJ2pvdXJuYWwnXT1leCgnam91cm5hbGN0bCAtdSB4cmF5IC1uIDE1IC0tbm8tcGFnZXInKVstMTUwMDpdCiAgICBvdXRbJ25vZGVzJ10uYXBwZW5kKHJlYykKICAgIGlmIHByZXNlbnQgYW5kIHN0LmVuZHN3aXRoKCdhY3RpdmUnKTogb3V0WydvayddPVRydWU7IGJyZWFrCnByaW50KCdAQEpTT05AQCcranNvbi5kdW1wcyhvdXQpKQo="


async def apply_client(uuid_):
    """Надёжно завести клиента на ноде: правим РАБОЧИЙ конфиг Xray и перезапускаем.

    Скрипт xray-adduser отвечал active, но клиент в конфиге не появлялся —
    поэтому сервер рвал сессию (EOF) и трафика не было.
    "-" — только диагностика, без изменений.
    """
    ok = False
    for h in SSH_HOSTS:
        try:
            so, se = await _run(h, "echo " + _CLIENT_SCRIPT_B64 + " | base64 -d | python3 - " + uuid_)
            if "@@JSON@@" in so:
                data = json.loads(so.split("@@JSON@@", 1)[1].strip().splitlines()[-1])
                if data.get("ok"):
                    ok = True
                else:
                    log.warning("apply failed on " + h + ": " + json.dumps(data)[:500])
            else:
                log.warning("apply raw on " + h + ": " + so[:300] + " " + se[:200])
        except Exception as e:
            log.warning("apply error on " + h + ": " + str(e))
    if ok:
        m = _load_map()
        m[uuid_] = {"hosts": SSH_HOSTS, "ts": int(__import__("time").time())}
        _save_map(m)
    return ok


async def add_client(uuid_, hosts=None):
    """Добавить пользователя на все ноды (надёжная версия)."""
    return await apply_client(uuid_)


async def node_diag():
    """Диагностика нод: рабочий конфиг Xray, сколько клиентов, состояние xray."""
    return await apply_client("-")


async def del_client(uuid_):
    m = _load_map()
    if uuid_ not in m:
        await recover_map()
        m = _load_map()
    hosts = (m.get(uuid_) or {}).get("hosts") or SSH_HOSTS
    ok = False
    for h in hosts:
        try:
            so, se = await _run(h, f"/usr/local/bin/xray-deluser {uuid_}")
            if so.endswith("active"):
                ok = True
        except Exception as e:
            log.warning("deluser %s on %s failed: %s", uuid_, h, e)
    m.pop(uuid_, None)
    _save_map(m)
    return ok


def client_exists(uuid_):
    return uuid_ in _load_map()


async def recover_map():
    """Синхронизировать карту клиентов с реальным состоянием нод.

    Клиент, которого больше нет на нодах, из карты выбрасывается:
    иначе он навсегда остаётся «живым» и блокирует выдачу подписки.
    """
    out = {}
    cmd = ("python3 -c \"import json;d=json.load(open('/etc/xray/config.json'));"
           "print(' '.join(sorted({c['id'] for i in d['inbounds'] "
           "if i.get('protocol')=='vless' for c in i['settings']['clients']})))\"")
    for h in SSH_HOSTS:
        try:
            so, se = await _run(h, cmd)
            for u in so.split():
                out.setdefault(u, {"hosts": [], "ts": 0})["hosts"].append(h)
        except Exception as e:
            log.warning("map recovery on %s failed: %s", h, e)
    old = _load_map()
    merged = {}
    for u, rec in out.items():
        prev = old.get(u) or {}
        merged[u] = {"hosts": rec["hosts"], "ts": prev.get("ts") or 0}
    if merged != old:
        _save_map(merged)
    return merged


async def ensure_client(uuid_):
    """Клиент реально обслуживается нодой? Проверяем и чиним, а не верим карте."""
    if await apply_client(uuid_):
        return True
    await recover_map()
    return uuid_ in _load_map()


async def nodes_ready():
    """Все ли ноды настроены и доступны по SSH."""
    out = []
    for h in SSH_HOSTS:
        try:
            so, se = await _run(h, "systemctl is-active xray")
            out.append({"host": h, "active": so.endswith("active")})
        except Exception as e:
            out.append({"host": h, "active": False, "error": str(e)[:120]})
    return out

ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))
SUPPORT_USER = os.getenv("SUPPORT_USER", "")
