"""Стабы aiogram/aiohttp-зависимостей: позволяет тестировать bot.py без установки пакетов."""
import sys, types


def _mod(name, **attrs):
    m = types.ModuleType(name)
    for k, v in attrs.items():
        setattr(m, k, v)
    sys.modules[name] = m
    return m


class _Router:
    def __init__(self): self.handlers = []
    def message(self, *a, **k):
        def deco(f): self.handlers.append(f); return f
        return deco
    callback_query = message
    pre_checkout_query = message


class _Bot:
    def __init__(self, *a, **k): pass
    async def send_invoice(self, *a, **k): return None
    async def send_message(self, *a, **k): return None
    async def set_chat_menu_button(self, *a, **k): return None
    async def set_my_commands(self, *a, **k): return None


class _Dispatcher:
    def __init__(self): self.router = _Router()
    def include_router(self, r): pass
    async def start_polling(self, *a, **k): pass


class _Filter:
    """Совместим с реальным aiogram: F.data.startswith("x") -> callable-фильтр."""

    class _Attr:
        def __init__(self, name): self.name = name
        def __getattr__(self, n):
            if n == "startswith":
                return lambda *a, **k: (lambda f: f)
            if n == "in_":
                return lambda *a, **k: (lambda f: f)
            return lambda *a, **k: (lambda f: f)

    def __getattr__(self, n):
        return _Filter._Attr(n)


class _InlineKeyboardMarkup:
    def __init__(self, **k): self.kw = k


class _InlineKeyboardButton:
    def __init__(self, **k): self.kw = k


class _LabeledPrice:
    def __init__(self, **k): self.kw = k


class _WebAppInfo:
    def __init__(self, **k): self.kw = k


class _Command:
    def __init__(self, *a, **k): pass


class _CommandObject:
    def __init__(self, *a, **k): pass


_mod("aiogram")
_mod("aiogram.types", InlineKeyboardMarkup=_InlineKeyboardMarkup,
     InlineKeyboardButton=_InlineKeyboardButton, LabeledPrice=_LabeledPrice,
     WebAppInfo=_WebAppInfo)
_mod("aiogram.enums", ParseMode=types.SimpleNamespace(HTML="HTML"))
_mod("aiogram.filters", Command=_Command, CommandObject=_CommandObject)
_mod("aiogram", Bot=_Bot, Dispatcher=_Dispatcher, Router=_Router, F=_Filter())
