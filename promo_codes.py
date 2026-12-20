# -*- coding: utf-8 -*-
"""Промокоды: выдача доступа по коду.

Схема: код -> тип -> срок в днях (или часах) -> лимит применений -> срок жизни.
Промокод выдаёт доступ тому, кто его активировал в приложении: продлевается
текущая подписка (или триал, если подписки ещё нет) на указанный срок.

Дополнительно: промокод может быть одноразовым (total=1) — для раздачи
знакомым на тест, и многоразовым (total=N) — для разовых кампаний.
"""

import hashlib
import secrets
import string

# Алфавит без похожих символов (0/O, 1/l) — код читают по телефону вслух.
ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"

# Типы промокодов: (ключ, срок в часах, лимит применений по умолчанию, подпись)
PROMO_TYPES = {
    "h24":    (24,       1,  "24 часа"),
    "h48":    (48,       1,  "48 часов"),
    "h72":    (72,       1,  "72 часа"),
    "d1":     (24*1,     1,  "1 день"),
    "d7":     (24*7,     1,  "7 дней"),
    "d30":    (24*30,    1,  "30 дней"),
    "d90":    (24*90,    1,  "90 дней"),
    "forever": (24*365*10, 1, "Постоянный доступ"),
}


def gen_code(prefix="ZD", length=6):
    """Генерирует код вида ZD-XXXXXX. Префикс отличает наши коды от чужих."""
    body = "".join(secrets.choice(ALPHABET) for _ in range(length))
    return f"{prefix}-{body}"


def code_hash(code):
    """Хэш кода для хранения. Сам код в базе не держим — только хэш."""
    return hashlib.sha256(code.strip().upper().encode("utf-8")).hexdigest()


def normalize(code):
    return (code or "").strip().upper().replace(" ", "")


def make_promo(conn, ptype="d7", total=1, prefix="ZD", expires_in=0, note=""):
    """Создаёт промокод. Возвращает (code, row_id).

    total=0 — без ограничения применений. expires_in — часов жизни кода,
    0 — бессрочный.
    """
    hours, default_total, label = PROMO_TYPES.get(ptype, (24 * 7, 1, "7 дней"))
    if total is None:
        total = default_total
    code = gen_code(prefix)
    h = code_hash(code)
    while conn.execute("SELECT id FROM promo_codes WHERE code_hash=?", (h,)).fetchone():
        code = gen_code(prefix)
        h = code_hash(code)
    now = int(__import__("time").time())
    expires_at = (now + expires_in * 3600) if expires_in else 0
    cur = conn.execute(
        "INSERT INTO promo_codes(code_hash, ptype, hours, total, used, expires_at, note, created) "
        "VALUES(?,?,?,?,0,?,?,?)",
        (h, ptype, hours, int(total), expires_at, note, now))
    conn.commit()
    return code, cur.lastrowid


def redeem(conn, code, uid):
    """Активирует промокод для uid.

    Возвращает (ok, сообщение, дней_добавлено).
    """
    import time as _t
    now = int(_t.time())
    h = code_hash(normalize(code))
    row = conn.execute("SELECT * FROM promo_codes WHERE code_hash=?", (h,)).fetchone()
    if not row:
        return False, "Промокод не найден или срок его действия истёк.", 0, ""
    if row["expires_at"] and row["expires_at"] < now:
        return False, "Срок действия промокода истёк.", 0, ""
    if row["total"] and row["used"] >= row["total"]:
        return False, "Промокод уже использован.", 0, ""
    # повторное применение тем же человеком не начисляет второй раз
    already = conn.execute(
        "SELECT id FROM promo_used WHERE code_hash=? AND uid=?",
        (h, uid)).fetchone()
    if already:
        return False, "Вы уже активировали этот промокод.", 0, ""
    hours = row["hours"]
    conn.execute("INSERT INTO promo_used(code_hash, uid, ts) VALUES(?,?,?)", (h, uid, now))
    conn.execute("UPDATE promo_codes SET used=used+1 WHERE id=?", (row["id"],))
    conn.commit()
    label = PROMO_TYPES.get(row["ptype"], (0, 0, "доступ"))[2]
    return True, "Промокод активирован: %s." % label, hours, label