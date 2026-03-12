from aiogram.utils.keyboard import InlineKeyboardBuilder

from .app_context import AMIR_USERNAME, BOOKING_STARS_30, BOOKING_STARS_50
from .storage import build_slots



#ADMIN
#----------------------------------
def admin_menu_kb():
    kb = InlineKeyboardBuilder()
    kb.button(text="📋 Показать записи", callback_data="admin_show_bookings")
    kb.button(text="➕ Создать запись", callback_data="admin_create_booking")
    kb.button(text="⛔ Закрыть слот", callback_data="admin_block_slot")
    kb.button(text="✅ Открыть слот", callback_data="admin_unblock_slot")
    kb.button(text="📅 Показать закрытые", callback_data="admin_show_blocked")
    kb.button(text="📊 Статистика", callback_data="admin_stats")
    kb.adjust(1)
    return kb.as_markup()
#----------------------------------



def main_menu_kb():
    kb = InlineKeyboardBuilder()
    kb.button(text="🖋️ Записаться на консультацию", callback_data="start_booking")
    kb.button(text="💸 Узнать прайс", callback_data="show_price")
    kb.button(text="❓ Задать вопрос Амиру", callback_data="ask_question")
    kb.button(text="📞 Написать Амиру лично", callback_data="show_contacts")
    kb.button(text="🎙️ Слушать подкаст", callback_data="show_podcast")
    kb.adjust(1)
    return kb.as_markup()

def back_menu_kb(back_cb="go_menu"):
    kb = InlineKeyboardBuilder()
    kb.button(text="↩️ Назад", callback_data=back_cb)
    kb.button(text="🏠 В меню", callback_data="go_menu")
    kb.adjust(2)
    return kb.as_markup()


def after_price_kb():
    kb = InlineKeyboardBuilder()
    kb.button(text="🖋️ Записаться на консультацию", callback_data="start_booking")
    kb.button(text="🏠 В меню", callback_data="go_menu")
    kb.adjust(1)
    return kb.as_markup()


def after_done_kb():
    kb = InlineKeyboardBuilder()
    kb.button(text="🏠 В меню", callback_data="go_menu")
    kb.button(text="💸 Узнать прайс", callback_data="show_price")
    kb.adjust(1)
    return kb.as_markup()


def resume_menu_kb():
    kb = InlineKeyboardBuilder()
    kb.button(text="▶️ Продолжить оформление записи", callback_data="resume_booking")
    kb.button(text="🗑️ Начать заново оформление", callback_data="restart_booking")
    kb.adjust(1)
    return kb.as_markup()


def timezone_kb():
    kb = InlineKeyboardBuilder()
    kb.button(text="МСК (UTC+3)", callback_data="tz_MSK")
    kb.button(text="Дубай (UTC+4)", callback_data="tz_DXB")
    kb.button(text="↩️ Назад", callback_data="back_to_request")
    kb.button(text="🏠 В меню", callback_data="go_menu")
    kb.adjust(2, 2, 1)
    return kb.as_markup()


def service_kb():
    kb = InlineKeyboardBuilder()
    kb.button(text=f"🖋️ Записаться на вводную сессию (60 мин) • {BOOKING_STARS_50} ⭐", callback_data="svc_50")
    kb.button(text=f"🖋️ Записаться на вводную сессию (90 мин) • {BOOKING_STARS_30} ⭐", callback_data="svc_30")
    kb.button(text="🏠 В меню", callback_data="go_menu")
    kb.adjust(1, 1, 1)
    return kb.as_markup()


def admin_service_kb():
    kb = InlineKeyboardBuilder()
    kb.button(text="Вводная сессия 60 мин", callback_data="admin_svc_50")
    kb.button(text="Вводная сессия 90 мин", callback_data="admin_svc_30")
    kb.button(text="🏠 В меню", callback_data="go_menu")
    kb.adjust(1, 1, 1)
    return kb.as_markup()


def payment_method_kb(service_code):
    kb = InlineKeyboardBuilder()

    kb.button(
        text="⭐ Оплатить Telegram Stars",
        callback_data=f"pay_stars|{service_code}"
    )

    kb.button(
        text="💳 Оплатить картой",
        callback_data=f"pay_card|{service_code}"
    )

    kb.button(
        text="⬅️ Назад",
        callback_data="back_to_pick_slot"
    )

    kb.adjust(1)

    return kb.as_markup()

def card_payment_kb():

    from aiogram.utils.keyboard import InlineKeyboardBuilder
    from .app_context import AMIR_USERNAME

    kb = InlineKeyboardBuilder()

    username = AMIR_USERNAME.replace("@", "")

    kb.button(
        text="💬 Написать Амиру",
        url=f"https://t.me/{username}"
    )

    kb.button(
        text="⬅️ Назад",
        callback_data="go_menu"
    )

    kb.adjust(1)

    return kb.as_markup()


def slots_kb():
    kb = InlineKeyboardBuilder()

    for s in build_slots():
        kb.button(text=s, callback_data=f"slot|{s}")

    kb.button(text="Предложить своё время ✍🏼", callback_data="slot_custom")
    kb.button(text="↩️ Назад", callback_data="back_to_timezone")
    kb.button(text="🏠 В меню", callback_data="go_menu")

    kb.adjust(3)

    return kb.as_markup()
