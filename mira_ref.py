# -*- coding: utf-8 -*-
"""Партнёрка Mira в VPN-боте «Защищённый доступ».

Схема работы:
  * /mira — пользователь получает реферальную ссылку Mira и инструкцию.
  * Если пользователь приходит в VPN-бот по ссылке Mira с меткой mira_<uid>,
    он получает бонусные дни в VPN, а мы получаем токены Mira
    (+30 за обычного реферала, +100 — если у реферала есть Telegram Premium).
    Размер бонуса начисляет сама платформа Mira — бот VPN узнать Premium
    приглашённого не может и это не проверяет.
  * Учёт: mira_attrib(uid, src_uid, ts) — кто пришёл и от кого.

Правовая рамка: вознаграждение за приглашение — это партнёрская ссылка
в Telegram-боте, а не реклама средства доступа к ресурсам. Тексты модуля
проходят через promo.safe_text() перед публикацией.
"""

import os
import time

# Реферальная ссылка проекта. Один на весь проект — бонус капает владельцу.
MIRA_REF_LINK = os.getenv("MIRA_REF_LINK", "https://t.me/mira?start=ref_5170284114")

# Бонусные дни VPN за то, что человек ушёл по ссылке Mira.
MIRA_BONUS_DAYS = int(os.getenv("MIRA_BONUS_DAYS", "3"))

# Дни VPN самому приглашённому (тот, кто пришёл по ссылке).
MIRA_INVITEE_DAYS = int(os.getenv("MIRA_INVITEE_DAYS", "1"))

# Тексты. Перед публикацией проходят через safe_text() — стоп-лист.
MIRA_TEXT = (
    "<b>Mira — ваш ИИ-ассистент</b>\n\n"
    "Mira помогает по проектам, разбирает сделки и ведёт ежедневные дебрифы. "
    "Мы тоже ею пользуемся — и рекомендуем.\n\n"
    "Ваша ссылка для приглашений:\n"
    "<code>{link}</code>\n\n"
    "Что происходит:\n"
    "• ваш друг открывает Mira по ссылке — он получает приветственные токены;\n"
    "• если у него есть Telegram Premium, бонус больше;\n"
    "• бонус начисляется платформой Mira на наш счёт.\n\n"
    "Ваша ссылка-приглашение в VPN-бот:\n"
    "<code>{invite}</code>\n\n"
    "Как это работает:\n"
    "• друг открывает VPN-бот по этой ссылке — у него {invitee} дн. доступа;\n"
    "• вам начисляется {days} дня дополнительного доступа к VPN;\n"
    "• один переход засчитывается один раз.\n\n"
    "Ссылку можно отправить любому — просто скопируйте строку выше."
)


def mira_link():
    """Реферальная ссылка Mira с меткой источника (для статистики)."""
    return MIRA_REF_LINK


def is_mira_payload(payload):
    """True, если deep-link ведёт через партнёрку Mira: mira_<uid>."""
    p = (payload or "").strip()
    return p.startswith("mira_")


def mira_src_uid(payload):
    """uid пригласившего из payload вида mira_<uid>."""
    p = (payload or "").strip()
    if not p.startswith("mira_"):
        return None
    raw = p[5:]
    if raw.startswith("ref_"):
        raw = raw[4:]
    raw = "".join(ch for ch in raw if ch.isdigit())
    if not raw:
        return None
    try:
        uid = int(raw)
    except (TypeError, ValueError):
        return None
    return uid if uid > 0 else None


def already_attributed(conn, uid):
    """True, если по этому uid переход уже засчитывали (бонус выдаётся один раз)."""
    try:
        row = conn.execute("SELECT 1 FROM mira_attrib WHERE uid=?",
                           (int(uid),)).fetchone()
        return bool(row)
    except Exception:
        return False


def record_attrib(conn, uid, src_uid, ts=None):
    """Записывает переход по партнёрской ссылке. Возвращает True при записи."""
    try:
        conn.execute(
            "INSERT OR REPLACE INTO mira_attrib(uid, src_uid, ts) VALUES(?,?,?)",
            (int(uid), int(src_uid), int(ts or time.time())))
        return True
    except Exception:
        return False


def personal_link(uid, bot_username=None):
    """Персональная ссылка-приглашение в VPN-бот с меткой пригласившего.

    Друг открывает бота по этой ссылке — переход засчитывается, и пригласившему
    начисляются бонусные дни VPN.
    """
    bot = bot_username or os.getenv("BOT_USERNAME", "zashishchenny_dostup_bot")
    return "https://t.me/%s?start=mira_ref_%s" % (bot, int(uid))


def init_db(conn):
    """Создаёт таблицу учёта. Вызывается рядом с остальной инициализацией БД."""
    conn.execute("""CREATE TABLE IF NOT EXISTS mira_attrib(
        uid INTEGER PRIMARY KEY, src_uid INTEGER, ts INTEGER)""")


def stats(conn):
    """Сводка: сколько переходов по партнёрке и сколько бонусов начислено."""
    try:
        n = conn.execute("SELECT COUNT(*) n FROM mira_attrib").fetchone()["n"]
    except Exception:
        n = 0
    return {"transitions": n, "bonus_days": MIRA_BONUS_DAYS}
