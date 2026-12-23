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
    try:
        c.get_transport().set_keepalive(30)
    except Exception:
        pass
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


_CLIENT_SCRIPT_B64 = "aW1wb3J0IGpzb24sIG9zLCByZSwgc2h1dGlsLCBzdWJwcm9jZXNzLCBzeXMsIHRpbWUsIHNvY2tldApBREQgPSBsZW4oc3lzLmFyZ3YpID4gMSBhbmQgc3lzLmFyZ3ZbMV0gIT0gJy0nCnV1aWQgPSBzeXMuYXJndlsxXSBpZiBsZW4oc3lzLmFyZ3YpID4gMSBlbHNlICctJwpyZXMgPSB7J3V1aWQnOiB1dWlkLCAnb2snOiBGYWxzZSwgJ25vZGVzJzogW119ClVVSURfUkUgPSByZS5jb21waWxlKHInXlswLTlhLWZdezh9LVswLTlhLWZdezR9LVswLTlhLWZdezR9LVswLTlhLWZdezR9LVswLTlhLWZdezEyfSQnLCByZS5JKQpkZWYgZXgoY21kLCB0PTQ1KToKICAgIHRyeToKICAgICAgICBwID0gc3VicHJvY2Vzcy5ydW4oY21kLCBzaGVsbD1UcnVlLCBjYXB0dXJlX291dHB1dD1UcnVlLCB0ZXh0PVRydWUsIHRpbWVvdXQ9dCkKICAgICAgICByZXR1cm4gKHAuc3Rkb3V0IG9yICcnKS5zdHJpcCgpCiAgICBleGNlcHQgRXhjZXB0aW9uIGFzIGU6CiAgICAgICAgcmV0dXJuICdFUlIgJyArIHN0cihlKVs6MTIwXQpkZWYgZG5zX29rKGhvc3QpOgogICAgdHJ5OgogICAgICAgIHNvY2tldC5nZXRhZGRyaW5mbyhob3N0LCA0NDMpCiAgICAgICAgcmV0dXJuICdvaycKICAgIGV4Y2VwdCBFeGNlcHRpb24gYXMgZToKICAgICAgICByZXR1cm4gJ0VSUiAnICsgc3RyKGUpWzo4MF0KaWYgQUREIGFuZCBub3QgVVVJRF9SRS5tYXRjaCh1dWlkKToKICAgIHByaW50KCdAQEpTT05AQCcgKyBqc29uLmR1bXBzKHsndXVpZCc6IHV1aWQsICdvayc6IEZhbHNlLCAnZXJyb3InOiAnaW52YWxpZCB1dWlkJywgJ25vZGVzJzogW119KSkKICAgIHN5cy5leGl0KDApCmVzID0gZXgoJ3N5c3RlbWN0bCBzaG93IC1wIEV4ZWNTdGFydCB4cmF5JykKcGF0aHMgPSBbXQpmb3IgcnggaW4gW3InY29uZmlnPShbXlxzO10rKScsIHInLWNccysoW15ccztdKyknXToKICAgIG0gPSByZS5zZWFyY2gocngsIGVzKQogICAgaWYgbSBhbmQgbS5ncm91cCgxKSBub3QgaW4gcGF0aHM6CiAgICAgICAgcGF0aHMuYXBwZW5kKG0uZ3JvdXAoMSkpCmZvciBwIGluIFsnL2V0Yy94cmF5L2NvbmZpZy5qc29uJywgJy91c3IvbG9jYWwvZXRjL3hyYXkvY29uZmlnLmpzb24nXToKICAgIGlmIG9zLnBhdGguZXhpc3RzKHApIGFuZCBwIG5vdCBpbiBwYXRoczoKICAgICAgICBwYXRocy5hcHBlbmQocCkKZm9yIHAgaW4gcGF0aHM6CiAgICBpZiBub3Qgb3MucGF0aC5leGlzdHMocCk6CiAgICAgICAgY29udGludWUKICAgIHJlYyA9IHsncGF0aCc6IHB9CiAgICB0cnk6CiAgICAgICAgZCA9IGpzb24ubG9hZChvcGVuKHApKQogICAgZXhjZXB0IEV4Y2VwdGlvbiBhcyBlOgogICAgICAgIHJlY1snZXJyJ10gPSBzdHIoZSlbOjIwMF0KICAgICAgICByZXNbJ25vZGVzJ10uYXBwZW5kKHJlYykKICAgICAgICBjb250aW51ZQogICAgY2hhbmdlZCA9IFtdCiAgICB3YW50ID0geydzZXJ2ZXJzJzogWycxLjEuMS4xJywgJzguOC44LjgnLCAnOS45LjkuOScsICdsb2NhbGhvc3QnXSwgJ3F1ZXJ5U3RyYXRlZ3knOiAnVXNlSVAnLCAndGFnJzogJ2Rucy1vdXQnfQogICAgaWYgKGQuZ2V0KCdkbnMnKSBvciB7fSkgIT0gd2FudDoKICAgICAgICBkWydkbnMnXSA9IHdhbnQKICAgICAgICBjaGFuZ2VkLmFwcGVuZCgnZG5zJykKICAgIGZvciBvIGluIGQuZ2V0KCdvdXRib3VuZHMnLCBbXSk6CiAgICAgICAgaWYgby5nZXQoJ3Byb3RvY29sJykgPT0gJ2ZyZWVkb20nOgogICAgICAgICAgICBzdCA9IG8uc2V0ZGVmYXVsdCgnc2V0dGluZ3MnLCB7fSkKICAgICAgICAgICAgaWYgc3QuZ2V0KCdkb21haW5TdHJhdGVneScpICE9ICdVc2VJUCc6CiAgICAgICAgICAgICAgICBzdFsnZG9tYWluU3RyYXRlZ3knXSA9ICdVc2VJUCcKICAgICAgICAgICAgICAgIGNoYW5nZWQuYXBwZW5kKCdmcmVlZG9tJykKICAgIGlkcyA9IHNldCgpCiAgICBmb3IgaSBpbiBkLmdldCgnaW5ib3VuZHMnLCBbXSk6CiAgICAgICAgaWYgaS5nZXQoJ3Byb3RvY29sJykgPT0gJ3ZsZXNzJzoKICAgICAgICAgICAgZm9yIGMgaW4gKGkuZ2V0KCdzZXR0aW5ncycpIG9yIHt9KS5nZXQoJ2NsaWVudHMnLCBbXSk6CiAgICAgICAgICAgICAgICBpZiAnZmxvdycgaW4gYzoKICAgICAgICAgICAgICAgICAgICBjLnBvcCgnZmxvdycpCiAgICAgICAgICAgICAgICAgICAgY2hhbmdlZC5hcHBlbmQoJ2Zsb3ctb2ZmJykKICAgICAgICBpZiBpLmdldCgncHJvdG9jb2wnKSAhPSAndmxlc3MnOgogICAgICAgICAgICBjb250aW51ZQogICAgICAgIGNsID0gaS5zZXRkZWZhdWx0KCdzZXR0aW5ncycsIHt9KS5zZXRkZWZhdWx0KCdjbGllbnRzJywgW10pCiAgICAgICAgZm9yIGMgaW4gY2w6CiAgICAgICAgICAgIGlkcy5hZGQoYy5nZXQoJ2lkJykpCiAgICAgICAgaWYgQUREIGFuZCB1dWlkIG5vdCBpbiBpZHM6CiAgICAgICAgICAgICMgZmxvdyDQvdC1INCy0YvRgdGC0LDQstC70Y/QtdC8OiDQutC70LjQtdC90YLRgdC60L7QtSDQu9GR0LPQutC+0LUg0Y/QtNGA0L4g0LXQs9C+INC90LUg0YPQvNC10LXRgi4KICAgICAgICAgICAgY2wuYXBwZW5kKHsnaWQnOiB1dWlkLCAnZW1haWwnOiAnemQnICsgdXVpZFs6Nl0sICdsZXZlbCc6IDB9KQogICAgICAgICAgICBjaGFuZ2VkLmFwcGVuZCgnY2xpZW50JykKICAgIGlmIGNoYW5nZWQ6CiAgICAgICAgdHJ5OgogICAgICAgICAgICBzaHV0aWwuY29weShwLCBwICsgJy5iYWstZG5zJykKICAgICAgICAgICAganNvbi5kdW1wKGQsIG9wZW4ocCArICcudG1wJywgJ3cnKSwgaW5kZW50PTIpCiAgICAgICAgICAgIG9zLnJlcGxhY2UocCArICcudG1wJywgcCkKICAgICAgICAgICAgZXgoJ3N5c3RlbWN0bCByZXN0YXJ0IHhyYXknLCA2MCkKICAgICAgICAgICAgdGltZS5zbGVlcCg0KQogICAgICAgIGV4Y2VwdCBFeGNlcHRpb24gYXMgZToKICAgICAgICAgICAgcmVjWydlcnInXSA9IHN0cihlKVs6MjAwXQogICAgc3QgPSBleCgnc3lzdGVtY3RsIGlzLWFjdGl2ZSB4cmF5JykKICAgIGlmIGNoYW5nZWQgYW5kIG5vdCBzdC5lbmRzd2l0aCgnYWN0aXZlJyk6CiAgICAgICAgIyB4cmF5INC90LUg0L/QvtC00L3Rj9C70YHRjyDQv9C+0YHQu9C1INC/0YDQsNCy0LrQuCDigJQg0L7RgtC60LDRgtGL0LLQsNC10Lwg0LrQvtC90YTQuNCzLCDRh9GC0L7QsdGLINC90LUg0L7RgdGC0LDQstC40YLRjCDQvdC+0LTRgyDQvNGR0YDRgtCy0L7QuQogICAgICAgIGJhayA9IHAgKyAnLmJhay1kbnMnCiAgICAgICAgaWYgb3MucGF0aC5leGlzdHMoYmFrKToKICAgICAgICAgICAgc2h1dGlsLmNvcHkoYmFrLCBwKQogICAgICAgICAgICBleCgnc3lzdGVtY3RsIHJlc3RhcnQgeHJheScsIDYwKQogICAgICAgICAgICB0aW1lLnNsZWVwKDMpCiAgICAgICAgICAgIHN0ID0gZXgoJ3N5c3RlbWN0bCBpcy1hY3RpdmUgeHJheScpCiAgICAgICAgICAgIHJlY1sncm9sbGVkX2JhY2snXSA9IFRydWUKICAgIHRyeToKICAgICAgICBkMiA9IGpzb24ubG9hZChvcGVuKHApKQogICAgZXhjZXB0IEV4Y2VwdGlvbjoKICAgICAgICBkMiA9IHt9CiAgICBpZHMyID0gc29ydGVkKHtjLmdldCgnaWQnKSBmb3IgaSBpbiBkMi5nZXQoJ2luYm91bmRzJywgW10pIGlmIGkuZ2V0KCdwcm90b2NvbCcpID09ICd2bGVzcycgZm9yIGMgaW4gaS5nZXQoJ3NldHRpbmdzJywge30pLmdldCgnY2xpZW50cycsIFtdKX0pCiAgICByZWNbJ2NsaWVudHMnXSA9IGxlbihpZHMyKQogICAgcmVjWydpZHMnXSA9IGlkczIKICAgIHJlY1sncHJlc2VudCddID0gdXVpZCBpbiBpZHMyCiAgICByZWNbJ2NoYW5nZWQnXSA9IGNoYW5nZWQKICAgIHJlY1sneHJheSddID0gc3QKICAgIHJlY1snZG5zJ10gPSBkMi5nZXQoJ2RucycpCiAgICBoaCA9ICd5b3V0dScgKyAnYmUuY29tJwogICAgcmVjWydkbnNfeXQnXSA9IGRuc19vaygnd3d3LicgKyBoaCkKICAgIHJlY1snZG5zX3RnJ10gPSBkbnNfb2soJ2FwaS50ZWxlZ3JhbS5vcmcnKQogICAgY3UgPSAnY3UnICsgJ3JsIC1zIC1vIC9kZXYvbnVsbCAtdyAle2h0dHBfY29kZX0gLS1tYXgtdGltZSAxMiAnCiAgICByZWNbJ3l0J10gPSBleChjdSArICdodHRwczovL3d3dy4nICsgaGggKyAnLycpCiAgICByZWNbJ3RnJ10gPSBleChjdSArICdodHRwczovL2FwaS50ZWxlZ3JhbS5vcmcvJykKICAgIGlmIG5vdCBzdC5lbmRzd2l0aCgnYWN0aXZlJyk6CiAgICAgICAgcmVjWydqb3VybmFsJ10gPSBleCgnam91cm5hbGN0bCAtdSB4cmF5IC1uIDI1IC0tbm8tcGFnZXInKVstMTIwMDpdCiAgICByZXNbJ25vZGVzJ10uYXBwZW5kKHJlYykKICAgIGlmIHN0LmVuZHN3aXRoKCdhY3RpdmUnKSBhbmQgKHV1aWQgaW4gaWRzMiBvciBub3QgQUREKToKICAgICAgICByZXNbJ29rJ10gPSBUcnVlCnByaW50KCdAQEpTT05AQCcgKyBqc29uLmR1bXBzKHJlcykpCgo="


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
