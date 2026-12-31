# -*- coding: utf-8 -*-
"""Патч контент-машины «Защищённый доступ» (январь 2027).

Что чинит:
  1) Дубли в каналах. В promo.py дедупликация очереди смотрела только на
     status='queued', поэтому каждый уже опубликованный пост засеивался
     заново каждые PROMO_TICK секунд. Здесь дедупликация по всем статусам.
  2) Тишину в каналах. Старая очередь (ноябрь–декабрь) не публиковалась
     с 25.12: неопубликованные старые посты убираются, новый контент-план
     засеивается заново.
  3) Контент-план пересобран на январь — технические факты о сервисе.

Модуль никогда не роняет запуск бота: все ошибки глотаются.
"""

import threading
import time

_PATCHED = False


def _clean_stale(conn, channel_map):
    """Убирает из очереди старые неопубликованные посты.

    Возвращает число удалённых записей.
    """
    new_texts = set()
    try:
        import promo_jan
        for _ch, _off, _t in promo_jan.CONTENT_PLAN:
            new_texts.add(_t)
    except Exception:
        return 0
    rows = conn.execute(
        "SELECT id, text FROM posts WHERE status='queued'").fetchall()
    removed = 0
    for r in rows:
        if r["text"] not in new_texts:
            conn.execute("DELETE FROM posts WHERE id=?", (r["id"],))
            removed += 1
    conn.commit()
    return removed


def _patch():
    global _PATCHED
    if _PATCHED:
        return
    try:
        import bot as botmod
    except Exception:
        return
    try:
        import promo_jan
    except Exception:
        return
    try:
        # bot.py делает `from promo import seed_posts, CONTENT_PLAN`, поэтому
        # патчить надо и сам модуль promo, и его копию в пространстве bot.
        import promo
        promo.CONTENT_PLAN = promo_jan.CONTENT_PLAN
        botmod.CONTENT_PLAN = promo_jan.CONTENT_PLAN

        _seed = promo_jan.seed_posts

        def seed_posts(conn, channel_map):
            try:
                removed = _clean_stale(conn, channel_map)
                if removed:
                    import logging
                    logging.getLogger("promo_patch").info(
                        "stale queued posts removed: %d", removed)
            except Exception:
                pass
            return _seed(conn, channel_map)

        promo.seed_posts = seed_posts
        botmod.seed_posts = seed_posts
        _PATCHED = True
        try:
            import logging
            logging.getLogger("promo_patch").info(
                "january content plan patched: %d posts", len(promo_jan.CONTENT_PLAN))
        except Exception:
            pass
    except Exception:
        return


def _worker():
    for _ in range(240):
        try:
            _patch()
            if _PATCHED:
                return
        except Exception:
            pass
        time.sleep(0.5)


try:
    threading.Thread(target=_worker, daemon=True).start()
except Exception:
    pass