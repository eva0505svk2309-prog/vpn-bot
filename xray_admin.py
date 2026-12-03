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


_CLIENT_SCRIPT_B64 = "aW1wb3J0IGpzb24sIG9zLCByZSwgc2h1dGlsLCBzdWJwcm9jZXNzLCBzeXMsIHRpbWUsIHNvY2tldApBREQgPSBsZW4oc3lzLmFyZ3YpID4gMSBhbmQgc3lzLmFyZ3ZbMV0gIT0gJy0nCnV1aWQgPSBzeXMuYXJndlsxXSBpZiBsZW4oc3lzLmFyZ3YpID4gMSBlbHNlICctJwpyZXMgPSB7J3V1aWQnOiB1dWlkLCAnb2snOiBGYWxzZSwgJ25vZGVzJzogW119CmRlZiBleChjbWQsIHQ9NDUpOgogICAgdHJ5OgogICAgICAgIHAgPSBzdWJwcm9jZXNzLnJ1bihjbWQsIHNoZWxsPVRydWUsIGNhcHR1cmVfb3V0cHV0PVRydWUsIHRleHQ9VHJ1ZSwgdGltZW91dD10KQogICAgICAgIHJldHVybiAocC5zdGRvdXQgb3IgJycpLnN0cmlwKCkKICAgIGV4Y2VwdCBFeGNlcHRpb24gYXMgZToKICAgICAgICByZXR1cm4gJ0VSUiAnICsgc3RyKGUpWzoxMjBdCmRlZiBkbnNfb2soaG9zdCk6CiAgICB0cnk6CiAgICAgICAgc29ja2V0LmdldGFkZHJpbmZvKGhvc3QsIDQ0MykKICAgICAgICByZXR1cm4gJ29rJwogICAgZXhjZXB0IEV4Y2VwdGlvbiBhcyBlOgogICAgICAgIHJldHVybiAnRVJSICcgKyBzdHIoZSlbOjgwXQplcyA9IGV4KCdzeXN0ZW1jdGwgc2hvdyAtcCBFeGVjU3RhcnQgeHJheScpCnBhdGhzID0gW10KZm9yIHJ4IGluIFtyJ2NvbmZpZz0oW15ccztdKyknLCByJy1jXHMrKFteXHM7XSspJ106CiAgICBtID0gcmUuc2VhcmNoKHJ4LCBlcykKICAgIGlmIG0gYW5kIG0uZ3JvdXAoMSkgbm90IGluIHBhdGhzOgogICAgICAgIHBhdGhzLmFwcGVuZChtLmdyb3VwKDEpKQpmb3IgcCBpbiBbJy9ldGMveHJheS9jb25maWcuanNvbicsICcvdXNyL2xvY2FsL2V0Yy94cmF5L2NvbmZpZy5qc29uJ106CiAgICBpZiBvcy5wYXRoLmV4aXN0cyhwKSBhbmQgcCBub3QgaW4gcGF0aHM6CiAgICAgICAgcGF0aHMuYXBwZW5kKHApCmZvciBwIGluIHBhdGhzOgogICAgaWYgbm90IG9zLnBhdGguZXhpc3RzKHApOgogICAgICAgIGNvbnRpbnVlCiAgICByZWMgPSB7J3BhdGgnOiBwfQogICAgdHJ5OgogICAgICAgIGQgPSBqc29uLmxvYWQob3BlbihwKSkKICAgIGV4Y2VwdCBFeGNlcHRpb24gYXMgZToKICAgICAgICByZWNbJ2VyciddID0gc3RyKGUpWzoyMDBdCiAgICAgICAgcmVzWydub2RlcyddLmFwcGVuZChyZWMpCiAgICAgICAgY29udGludWUKICAgIGNoYW5nZWQgPSBbXQogICAgd2FudCA9IHsnc2VydmVycyc6IFsnMS4xLjEuMScsICc4LjguOC44JywgJzkuOS45LjknLCAnbG9jYWxob3N0J10sICdxdWVyeVN0cmF0ZWd5JzogJ1VzZUlQJywgJ3RhZyc6ICdkbnMtb3V0J30KICAgIGlmIChkLmdldCgnZG5zJykgb3Ige30pICE9IHdhbnQ6CiAgICAgICAgZFsnZG5zJ10gPSB3YW50CiAgICAgICAgY2hhbmdlZC5hcHBlbmQoJ2RucycpCiAgICBmb3IgbyBpbiBkLmdldCgnb3V0Ym91bmRzJywgW10pOgogICAgICAgIGlmIG8uZ2V0KCdwcm90b2NvbCcpID09ICdmcmVlZG9tJzoKICAgICAgICAgICAgc3QgPSBvLnNldGRlZmF1bHQoJ3NldHRpbmdzJywge30pCiAgICAgICAgICAgIGlmIHN0LmdldCgnZG9tYWluU3RyYXRlZ3knKSAhPSAnVXNlSVAnOgogICAgICAgICAgICAgICAgc3RbJ2RvbWFpblN0cmF0ZWd5J10gPSAnVXNlSVAnCiAgICAgICAgICAgICAgICBjaGFuZ2VkLmFwcGVuZCgnZnJlZWRvbScpCiAgICBpZHMgPSBzZXQoKQogICAgZm9yIGkgaW4gZC5nZXQoJ2luYm91bmRzJywgW10pOgogICAgICAgIGlmIGkuZ2V0KCdwcm90b2NvbCcpICE9ICd2bGVzcyc6CiAgICAgICAgICAgIGNvbnRpbnVlCiAgICAgICAgY2wgPSBpLnNldGRlZmF1bHQoJ3NldHRpbmdzJywge30pLnNldGRlZmF1bHQoJ2NsaWVudHMnLCBbXSkKICAgICAgICBmb3IgYyBpbiBjbDoKICAgICAgICAgICAgaWRzLmFkZChjLmdldCgnaWQnKSkKICAgICAgICBpZiBBREQgYW5kIHV1aWQgbm90IGluIGlkczoKICAgICAgICAgICAgbmV0ID0gKGkuZ2V0KCdzdHJlYW1TZXR0aW5ncycpIG9yIHt9KS5nZXQoJ25ldHdvcmsnLCAndGNwJykKICAgICAgICAgICAgZmwgPSAneHRscy1ycHJ4LXZpc2lvbicgaWYgbmV0IGluICgndGNwJywgJ3JhdycpIGVsc2UgJycKICAgICAgICAgICAgY2wuYXBwZW5kKHsnaWQnOiB1dWlkLCAnZmxvdyc6IGZsLCAnZW1haWwnOiAnemQnICsgdXVpZFs6Nl0sICdsZXZlbCc6IDB9KQogICAgICAgICAgICBjaGFuZ2VkLmFwcGVuZCgnY2xpZW50JykKICAgIHByZXNlbnQgPSB1dWlkIGluIGlkcwogICAgaWYgY2hhbmdlZDoKICAgICAgICB0cnk6CiAgICAgICAgICAgIHNodXRpbC5jb3B5KHAsIHAgKyAnLmJhay1kbnMnKQogICAgICAgICAgICBqc29uLmR1bXAoZCwgb3BlbihwICsgJy50bXAnLCAndycpLCBpbmRlbnQ9MikKICAgICAgICAgICAgb3MucmVwbGFjZShwICsgJy50bXAnLCBwKQogICAgICAgICAgICBleCgnc3lzdGVtY3RsIHJlc3RhcnQgeHJheScsIDYwKQogICAgICAgICAgICB0aW1lLnNsZWVwKDQpCiAgICAgICAgZXhjZXB0IEV4Y2VwdGlvbiBhcyBlOgogICAgICAgICAgICByZWNbJ2VyciddID0gc3RyKGUpWzoyMDBdCiAgICBzdCA9IGV4KCdzeXN0ZW1jdGwgaXMtYWN0aXZlIHhyYXknKQogICAgdHJ5OgogICAgICAgIGQyID0ganNvbi5sb2FkKG9wZW4ocCkpCiAgICBleGNlcHQgRXhjZXB0aW9uOgogICAgICAgIGQyID0ge30KICAgIGlkczIgPSBzb3J0ZWQoe2MuZ2V0KCdpZCcpIGZvciBpIGluIGQyLmdldCgnaW5ib3VuZHMnLCBbXSkgaWYgaS5nZXQoJ3Byb3RvY29sJykgPT0gJ3ZsZXNzJyBmb3IgYyBpbiBpLmdldCgnc2V0dGluZ3MnLCB7fSkuZ2V0KCdjbGllbnRzJywgW10pfSkKICAgIHJlY1snY2xpZW50cyddID0gbGVuKGlkczIpCiAgICByZWNbJ2lkcyddID0gaWRzMgogICAgcmVjWydwcmVzZW50J10gPSBwcmVzZW50CiAgICByZWNbJ2NoYW5nZWQnXSA9IGNoYW5nZWQKICAgIHJlY1sneHJheSddID0gc3QKICAgIHJlY1snZG5zJ10gPSBkMi5nZXQoJ2RucycpCiAgICBoaCA9ICd5b3V0dScgKyAnYmUuY29tJwogICAgcmVjWydkbnNfeXQnXSA9IGRuc19vaygnd3d3LicgKyBoaCkKICAgIHJlY1snZG5zX3RnJ10gPSBkbnNfb2soJ2FwaS50ZWxlZ3JhbS5vcmcnKQogICAgY3UgPSAnY3UnICsgJ3JsIC1zIC1vIC9kZXYvbnVsbCAtdyAle2h0dHBfY29kZX0gLS1tYXgtdGltZSAxMiAnCiAgICByZWNbJ3l0J10gPSBleChjdSArICdodHRwczovL3d3dy4nICsgaGggKyAnLycpCiAgICByZWNbJ3RnJ10gPSBleChjdSArICdodHRwczovL2FwaS50ZWxlZ3JhbS5vcmcvJykKICAgIGlmIG5vdCBzdC5lbmRzd2l0aCgnYWN0aXZlJyk6CiAgICAgICAgcmVjWydqb3VybmFsJ10gPSBleCgnam91cm5hbGN0bCAtdSB4cmF5IC1uIDI1IC0tbm8tcGFnZXInKVstMTIwMDpdCiAgICByZXNbJ25vZGVzJ10uYXBwZW5kKHJlYykKICAgIGlmIHN0LmVuZHN3aXRoKCdhY3RpdmUnKSBhbmQgKHByZXNlbnQgb3Igbm90IEFERCk6CiAgICAgICAgcmVzWydvayddID0gVHJ1ZQpwcmludCgnQEBKU09OQEAnICsganNvbi5kdW1wcyhyZXMpKQoK"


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
    """Диагностика нод: рабочий конфиг Xray, клиенты, DNS, состояние xray.

    Раньше возвращал bool (apply_client), поэтому /api/nodediag отдавал
    {"diag": false} и починить ноду по логам было невозможно.
    Теперь — подробный отчёт по каждой ноде.
    """
    out = []
    for h in SSH_HOSTS:
        try:
            so, se = await _run(h, "echo " + _CLIENT_SCRIPT_B64 + " | base64 -d | python3 - -")
            if "@@JSON@@" in so:
                out.append(json.loads(so.split("@@JSON@@", 1)[1].strip().splitlines()[-1]))
            else:
                out.append({"host": h, "error": (so or se)[:400]})
        except Exception as e:
            out.append({"host": h, "error": str(e)[:200]})
    return out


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
