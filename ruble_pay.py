# -*- coding: utf-8 -*-
"""Оплата в рублях картой/СБП — вне Telegram.

Зачем: правило Telegram требует оплаты цифровых товаров внутри мессенджера
только через Stars. Оплата на стороннем сайте — легальный обход, и деньги
приходят сразу в рублях на карту самозанятого, без Fragment/TON/115-ФЗ.

Схема:
  1. Пользователь жмёт «Оплатить картой» на странице /pay.
  2. Создаётся заказ в pay_orders со сроком и суммой.
  3. Если задан YOOKASSA_SHOP_ID — уходит запрос в ЮKassa, клиенту отдаётся
     confirmation_url. Иначе заказ ждёт ручного подтверждения админом.
  4. Провайдер присылает вебхук /api/pay/webhook — заказ подтверждается,
     доступ продлевается автоматически, пользователю уходит уведомление.
"""

import json
import time
import urllib.request

# Тарифы в рублях. Стартовые цены подобраны под рынок РФ (250-350 ₽/мес),
# скидка за длинные сроки — как у конкурентов.
RUB_PLANS = {
    "1d":   (99,    1),
    "7d":   (250,   7),
    "30d":  (690,   30),
    "90d":  (1800,  90),
    "365d": (6000,  365),
}

YOOKASSA_URL = "https://api.yookassa.ru/v3/payments"


def _env(name):
    import os
    return os.getenv(name, "")


def rub_plan(plan):
    return RUB_PLANS.get(plan)


def create_order(conn, uid, plan, email=""):
    """Создаёт заказ. Возвращает (ok, message, order_dict)."""
    pr = rub_plan(plan)
    if not pr:
        return False, "Неизвестный тариф", None
    price, days = pr
    now = int(time.time())
    oid = "ord_%d_%d" % (uid, now)
    conn.execute(
        "INSERT OR REPLACE INTO pay_orders(id, uid, plan, amount, days, email, "
        "status, provider, created, paid_at) VALUES(?,?,?,?,?,?,?,?,?,0)",
        (oid, uid, plan, price, days, email, "created", "", now))
    conn.commit()
    order = {"id": oid, "uid": uid, "plan": plan, "amount": price,
             "days": days, "status": "created"}
    pay_url = _yookassa_create(oid, plan, price, uid, email)
    if pay_url:
        conn.execute("UPDATE pay_orders SET provider=?, status='pending' WHERE id=?",
                     ("yookassa", oid))
        conn.commit()
        order["status"] = "pending"
        order["pay_url"] = pay_url
    return True, "", order


def _yookassa_create(oid, plan, price, uid, email):
    """Создаёт платёж в ЮKassa. None — если провайдер не настроен или ошибка."""
    shop = _env("YOOKASSA_SHOP_ID")
    secret = _env("YOOKASSA_SECRET")
    if not shop or not secret:
        return None
    body = {
        "amount": {"value": "%d.00" % price, "currency": "RUB"},
        "capture": True,
        "confirmation": {"type": "redirect", "return_url":
                         "https://%s/pay/done?order=%s" % (_host(), oid)},
        "description": "Доступ к защищённому каналу, %s" % plan,
        "metadata": {"order_id": oid, "uid": str(uid), "plan": plan},
    }
    if email:
        body["receipt"] = {"customer": {"email": email},
                           "items": [{"description": "Доступ", "quantity": "1.00",
                                      "amount": {"value": "%d.00" % price, "currency": "RUB"},
                                      "vat_code": 1}]}
    req = urllib.request.Request(
        YOOKASSA_URL, data=json.dumps(body).encode("utf-8"), method="POST",
        headers={"Content-Type": "application/json",
                 "Authorization": "Basic " + _b64(shop + ":" + secret)})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            j = json.loads(r.read().decode("utf-8"))
        return (j.get("confirmation") or {}).get("confirmation_url") or ""
    except Exception:
        return None


def _b64(s):
    import base64
    return base64.b64encode(s.encode("utf-8")).decode("ascii")


def _host():
    import os
    return os.getenv("SUB_HOST", "vpn-bot-production-8de0ead2.up.railway.app")


def confirm_order(conn, oid, provider=""):
    """Подтверждает заказ. Возвращает (ok, message, order_dict)."""
    row = conn.execute("SELECT * FROM pay_orders WHERE id=?", (oid,)).fetchone()
    if not row:
        return False, "Заказ не найден", None
    if row["status"] == "paid":
        return True, "Заказ уже оплачен", dict(row)
    now = int(time.time())
    conn.execute("UPDATE pay_orders SET status='paid', paid_at=?, provider=? WHERE id=?",
                 (now, provider or row["provider"], oid))
    conn.commit()
    return True, "", dict(conn.execute("SELECT * FROM pay_orders WHERE id=?", (oid,)).fetchone())


def order_by_id(conn, oid):
    row = conn.execute("SELECT * FROM pay_orders WHERE id=?", (oid,)).fetchone()
    return dict(row) if row else None
