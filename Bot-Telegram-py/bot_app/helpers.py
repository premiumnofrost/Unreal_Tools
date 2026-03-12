from typing import Optional

from aiogram.exceptions import TelegramBadRequest
from aiogram.types import CallbackQuery, LabeledPrice

from .app_context import bot
from .keyboards import main_menu_kb


def get_service_title(service_code: str) -> str:
    mapping = {
        "svc_50": "Вводная сессия 60 мин",
        "svc_30": "Вводная сессия 90 мин",
    }
    return mapping.get(service_code, "Консультация")


async def safe_answer(call: CallbackQuery, text: Optional[str] = None, show_alert: bool = False):
    try:
        if text is None:
            await call.answer()
        else:
            await call.answer(text, show_alert=show_alert)
    except TelegramBadRequest:
        pass


async def send_payment_invoice(chat_id: int, data: dict):
    service_code = data.get("service_code", "svc_50")
    service_name = data.get("service") or get_service_title(service_code)
    service_price = int(data.get("stars_amount", 1))
    payload = data.get("invoice_payload") or f"booking:{service_code}"
    prices = [LabeledPrice(label=service_name, amount=service_price)]
    await bot.send_invoice(chat_id=chat_id, title=f"Оплата записи: {service_name}", description=f"Оплата консультации перед записью на {service_name}.", payload=payload, currency="XTR", prices=prices, provider_token="")


async def show_main_menu(message, text: str = "Хорошо, вот что доступно:"):
    await message.answer(text, reply_markup=main_menu_kb())
