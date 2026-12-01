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


async def add_client(uuid_, hosts=None):
    """Добавить пользователя на все ноды. True если хотя бы одна нода приняла."""
    hosts = hosts or SSH_HOSTS
    ok = False
    for h in hosts:
        try:
            so, se = await _run(h, f"/usr/local/bin/xray-adduser {uuid_}")
            if so.endswith("active"):
                ok = True
            else:
                log.warning("adduser %s on %s: %s %s", uuid_, h, so, se[:200])
        except Exception as e:
            log.warning("adduser %s on %s failed: %s", uuid_, h, e)
    if ok:
        m = _load_map()
        m[uuid_] = {"hosts": hosts, "ts": int(__import__("time").time())}
        _save_map(m)
    return ok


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
    """Клиент точно есть на нодах? Если нет данных — восстановить карту с нод."""
    if uuid_ in _load_map():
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
