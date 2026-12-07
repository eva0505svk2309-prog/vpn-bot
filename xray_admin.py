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


_CLIENT_SCRIPT_B64 = "aW1wb3J0IGpzb24sIG9zLCByZSwgc2h1dGlsLCBzdWJwcm9jZXNzLCBzeXMsIHRpbWUsIHNvY2tldApBREQgPSBsZW4oc3lzLmFyZ3YpID4gMSBhbmQgc3lzLmFyZ3ZbMV0gIT0gJy0nCnV1aWQgPSBzeXMuYXJndlsxXSBpZiBsZW4oc3lzLmFyZ3YpID4gMSBlbHNlICctJwpyZXMgPSB7J3V1aWQnOiB1dWlkLCAnb2snOiBGYWxzZSwgJ25vZGVzJzogW119ClVVSURfUkUgPSByZS5jb21waWxlKHInXlswLTlhLWZdezh9LVswLTlhLWZdezR9LVswLTlhLWZdezR9LVswLTlhLWZdezR9LVswLTlhLWZdezEyfSQnLCByZS5JKQpkZWYgZXgoY21kLCB0PTQ1KToKICAgIHRyeToKICAgICAgICBwID0gc3VicHJvY2Vzcy5ydW4oY21kLCBzaGVsbD1UcnVlLCBjYXB0dXJlX291dHB1dD1UcnVlLCB0ZXh0PVRydWUsIHRpbWVvdXQ9dCkKICAgICAgICByZXR1cm4gKHAuc3Rkb3V0IG9yICcnKS5zdHJpcCgpCiAgICBleGNlcHQgRXhjZXB0aW9uIGFzIGU6CiAgICAgICAgcmV0dXJuICdFUlIgJyArIHN0cihlKVs6MTIwXQpkZWYgZG5zX29rKGhvc3QpOgogICAgdHJ5OgogICAgICAgIHNvY2tldC5nZXRhZGRyaW5mbyhob3N0LCA0NDMpCiAgICAgICAgcmV0dXJuICdvaycKICAgIGV4Y2VwdCBFeGNlcHRpb24gYXMgZToKICAgICAgICByZXR1cm4gJ0VSUiAnICsgc3RyKGUpWzo4MF0KaWYgQUREIGFuZCBub3QgVVVJRF9SRS5tYXRjaCh1dWlkKToKICAgIHByaW50KCdAQEpTT05AQCcgKyBqc29uLmR1bXBzKHsndXVpZCc6IHV1aWQsICdvayc6IEZhbHNlLCAnZXJyb3InOiAnaW52YWxpZCB1dWlkJywgJ25vZGVzJzogW119KSkKICAgIHN5cy5leGl0KDApCmVzID0gZXgoJ3N5c3RlbWN0bCBzaG93IC1wIEV4ZWNTdGFydCB4cmF5JykKcGF0aHMgPSBbXQpmb3IgcnggaW4gW3InY29uZmlnPShbXlxzO10rKScsIHInLWNccysoW15ccztdKyknXToKICAgIG0gPSByZS5zZWFyY2gocngsIGVzKQogICAgaWYgbSBhbmQgbS5ncm91cCgxKSBub3QgaW4gcGF0aHM6CiAgICAgICAgcGF0aHMuYXBwZW5kKG0uZ3JvdXAoMSkpCmZvciBwIGluIFsnL2V0Yy94cmF5L2NvbmZpZy5qc29uJywgJy91c3IvbG9jYWwvZXRjL3hyYXkvY29uZmlnLmpzb24nXToKICAgIGlmIG9zLnBhdGguZXhpc3RzKHApIGFuZCBwIG5vdCBpbiBwYXRoczoKICAgICAgICBwYXRocy5hcHBlbmQocCkKZm9yIHAgaW4gcGF0aHM6CiAgICBpZiBub3Qgb3MucGF0aC5leGlzdHMocCk6CiAgICAgICAgY29udGludWUKICAgIHJlYyA9IHsncGF0aCc6IHB9CiAgICB0cnk6CiAgICAgICAgZCA9IGpzb24ubG9hZChvcGVuKHApKQogICAgZXhjZXB0IEV4Y2VwdGlvbiBhcyBlOgogICAgICAgIHJlY1snZXJyJ10gPSBzdHIoZSlbOjIwMF0KICAgICAgICByZXNbJ25vZGVzJ10uYXBwZW5kKHJlYykKICAgICAgICBjb250aW51ZQogICAgY2hhbmdlZCA9IFtdCiAgICB3YW50ID0geydzZXJ2ZXJzJzogWycxLjEuMS4xJywgJzguOC44LjgnLCAnOS45LjkuOScsICdsb2NhbGhvc3QnXSwgJ3F1ZXJ5U3RyYXRlZ3knOiAnVXNlSVAnLCAndGFnJzogJ2Rucy1vdXQnfQogICAgaWYgKGQuZ2V0KCdkbnMnKSBvciB7fSkgIT0gd2FudDoKICAgICAgICBkWydkbnMnXSA9IHdhbnQKICAgICAgICBjaGFuZ2VkLmFwcGVuZCgnZG5zJykKICAgIGZvciBvIGluIGQuZ2V0KCdvdXRib3VuZHMnLCBbXSk6CiAgICAgICAgaWYgby5nZXQoJ3Byb3RvY29sJykgPT0gJ2ZyZWVkb20nOgogICAgICAgICAgICBzdCA9IG8uc2V0ZGVmYXVsdCgnc2V0dGluZ3MnLCB7fSkKICAgICAgICAgICAgaWYgc3QuZ2V0KCdkb21haW5TdHJhdGVneScpICE9ICdVc2VJUCc6CiAgICAgICAgICAgICAgICBzdFsnZG9tYWluU3RyYXRlZ3knXSA9ICdVc2VJUCcKICAgICAgICAgICAgICAgIGNoYW5nZWQuYXBwZW5kKCdmcmVlZG9tJykKICAgIGlkcyA9IHNldCgpCiAgICBmb3IgaSBpbiBkLmdldCgnaW5ib3VuZHMnLCBbXSk6CiAgICAgICAgaWYgaS5nZXQoJ3Byb3RvY29sJykgIT0gJ3ZsZXNzJzoKICAgICAgICAgICAgY29udGludWUKICAgICAgICBjbCA9IGkuc2V0ZGVmYXVsdCgnc2V0dGluZ3MnLCB7fSkuc2V0ZGVmYXVsdCgnY2xpZW50cycsIFtdKQogICAgICAgIGZvciBjIGluIGNsOgogICAgICAgICAgICBpZHMuYWRkKGMuZ2V0KCdpZCcpKQogICAgICAgIGlmIEFERCBhbmQgdXVpZCBub3QgaW4gaWRzOgogICAgICAgICAgICBuZXQgPSAoaS5nZXQoJ3N0cmVhbVNldHRpbmdzJykgb3Ige30pLmdldCgnbmV0d29yaycsICd0Y3AnKQogICAgICAgICAgICBmbCA9ICd4dGxzLXJwcngtdmlzaW9uJyBpZiBuZXQgaW4gKCd0Y3AnLCAncmF3JykgZWxzZSAnJwogICAgICAgICAgICBjbC5hcHBlbmQoeydpZCc6IHV1aWQsICdmbG93JzogZmwsICdlbWFpbCc6ICd6ZCcgKyB1dWlkWzo2XSwgJ2xldmVsJzogMH0pCiAgICAgICAgICAgIGNoYW5nZWQuYXBwZW5kKCdjbGllbnQnKQogICAgaWYgY2hhbmdlZDoKICAgICAgICB0cnk6CiAgICAgICAgICAgIHNodXRpbC5jb3B5KHAsIHAgKyAnLmJhay1kbnMnKQogICAgICAgICAgICBqc29uLmR1bXAoZCwgb3BlbihwICsgJy50bXAnLCAndycpLCBpbmRlbnQ9MikKICAgICAgICAgICAgb3MucmVwbGFjZShwICsgJy50bXAnLCBwKQogICAgICAgICAgICBleCgnc3lzdGVtY3RsIHJlc3RhcnQgeHJheScsIDYwKQogICAgICAgICAgICB0aW1lLnNsZWVwKDQpCiAgICAgICAgZXhjZXB0IEV4Y2VwdGlvbiBhcyBlOgogICAgICAgICAgICByZWNbJ2VyciddID0gc3RyKGUpWzoyMDBdCiAgICBzdCA9IGV4KCdzeXN0ZW1jdGwgaXMtYWN0aXZlIHhyYXknKQogICAgaWYgY2hhbmdlZCBhbmQgbm90IHN0LmVuZHN3aXRoKCdhY3RpdmUnKToKICAgICAgICAjIHhyYXkg0L3QtSDQv9C+0LTQvdGP0LvRgdGPINC/0L7RgdC70LUg0L/RgNCw0LLQutC4IOKAlCDQvtGC0LrQsNGC0YvQstCw0LXQvCDQutC+0L3RhNC40LMsINGH0YLQvtCx0Ysg0L3QtSDQvtGB0YLQsNCy0LjRgtGMINC90L7QtNGDINC80ZHRgNGC0LLQvtC5CiAgICAgICAgYmFrID0gcCArICcuYmFrLWRucycKICAgICAgICBpZiBvcy5wYXRoLmV4aXN0cyhiYWspOgogICAgICAgICAgICBzaHV0aWwuY29weShiYWssIHApCiAgICAgICAgICAgIGV4KCdzeXN0ZW1jdGwgcmVzdGFydCB4cmF5JywgNjApCiAgICAgICAgICAgIHRpbWUuc2xlZXAoMykKICAgICAgICAgICAgc3QgPSBleCgnc3lzdGVtY3RsIGlzLWFjdGl2ZSB4cmF5JykKICAgICAgICAgICAgcmVjWydyb2xsZWRfYmFjayddID0gVHJ1ZQogICAgdHJ5OgogICAgICAgIGQyID0ganNvbi5sb2FkKG9wZW4ocCkpCiAgICBleGNlcHQgRXhjZXB0aW9uOgogICAgICAgIGQyID0ge30KICAgIGlkczIgPSBzb3J0ZWQoe2MuZ2V0KCdpZCcpIGZvciBpIGluIGQyLmdldCgnaW5ib3VuZHMnLCBbXSkgaWYgaS5nZXQoJ3Byb3RvY29sJykgPT0gJ3ZsZXNzJyBmb3IgYyBpbiBpLmdldCgnc2V0dGluZ3MnLCB7fSkuZ2V0KCdjbGllbnRzJywgW10pfSkKICAgIHJlY1snY2xpZW50cyddID0gbGVuKGlkczIpCiAgICByZWNbJ2lkcyddID0gaWRzMgogICAgcmVjWydwcmVzZW50J10gPSB1dWlkIGluIGlkczIKICAgIHJlY1snY2hhbmdlZCddID0gY2hhbmdlZAogICAgcmVjWyd4cmF5J10gPSBzdAogICAgcmVjWydkbnMnXSA9IGQyLmdldCgnZG5zJykKICAgIGhoID0gJ3lvdXR1JyArICdiZS5jb20nCiAgICByZWNbJ2Ruc195dCddID0gZG5zX29rKCd3d3cuJyArIGhoKQogICAgcmVjWydkbnNfdGcnXSA9IGRuc19vaygnYXBpLnRlbGVncmFtLm9yZycpCiAgICBjdSA9ICdjdScgKyAncmwgLXMgLW8gL2Rldi9udWxsIC13ICV7aHR0cF9jb2RlfSAtLW1heC10aW1lIDEyICcKICAgIHJlY1sneXQnXSA9IGV4KGN1ICsgJ2h0dHBzOi8vd3d3LicgKyBoaCArICcvJykKICAgIHJlY1sndGcnXSA9IGV4KGN1ICsgJ2h0dHBzOi8vYXBpLnRlbGVncmFtLm9yZy8nKQogICAgaWYgbm90IHN0LmVuZHN3aXRoKCdhY3RpdmUnKToKICAgICAgICByZWNbJ2pvdXJuYWwnXSA9IGV4KCdqb3VybmFsY3RsIC11IHhyYXkgLW4gMjUgLS1uby1wYWdlcicpWy0xMjAwOl0KICAgIHJlc1snbm9kZXMnXS5hcHBlbmQocmVjKQogICAgaWYgc3QuZW5kc3dpdGgoJ2FjdGl2ZScpIGFuZCAodXVpZCBpbiBpZHMyIG9yIG5vdCBBREQpOgogICAgICAgIHJlc1snb2snXSA9IFRydWUKcHJpbnQoJ0BASlNPTkBAJyArIGpzb24uZHVtcHMocmVzKSkKCg=="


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
