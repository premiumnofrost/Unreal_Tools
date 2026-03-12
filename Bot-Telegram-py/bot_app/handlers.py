import asyncio
from datetime import datetime

from aiogram import F
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, FSInputFile, Message, PreCheckoutQuery
from aiogram.utils.keyboard import InlineKeyboardBuilder

from .app_context import (
    ADMIN_CHAT_ID,
    ADMIN_USER_ID,
    AMIR_USERNAME,
    BLOCKED_SLOTS_FILE,
    BOOKING_STARS_30,
    BOOKING_STARS_50,
    LEADS_FILE,
    PHOTO_PATH,
    PODCAST_URL,
    PRICE_PDF_PATH,
    REMINDER_CHECK_SECONDS,
    TIMEZONE_NAME,
    TZ,
    bot,
    dp,
)
from .helpers import get_service_title, safe_answer, send_payment_invoice
from .keyboards import (
    admin_menu_kb,
    after_price_kb,
    back_menu_kb,
    card_payment_kb,
    main_menu_kb,
    payment_method_kb,
    resume_menu_kb,
    service_kb,
    slots_kb,
    timezone_kb,
)
from .states import AdminForm, LeadForm
from .storage import (
    add_blocked_slot,
    append_lead_to_file,
    clear_user_progress,
    get_blocked_slots,
    get_booked_slots,
    get_user_progress,
    is_admin,
    load_json_list,
    normalize_slot,
    parse_slot_to_dt,
    remove_blocked_slot,
    reserve_slot,
    save_json_list,
    set_user_progress,
    add_user,
    get_users_count,
)


def _service_map():
    return {
        "svc_50": ("Вводная сессия 60 мин", BOOKING_STARS_50),
        "svc_30": ("Вводная сессия 90 мин", BOOKING_STARS_30),
    }


#------------------------------------------------------------------------------------------------
#------------------------------------------------------------------------------------------------
#------------------------------------------------------------------------------------------------
#------------------------------------------------------------------------------------------------
#------------------------------------------------------------------------------------------------

# ADMIN MENU

from aiogram.filters import Command


@dp.message(Command("admin"))
async def admin_cmd(message: Message, state: FSMContext):

    if not is_admin(message.from_user.id, ADMIN_USER_ID):
        await message.answer("Эта команда доступна только администратору.")
        return

    await state.clear()

    await message.answer(
        "Меню администратора:",
        reply_markup=admin_menu_kb()
    )


    
@dp.callback_query(F.data == "admin_show_bookings")
async def admin_show_bookings(call: CallbackQuery):
    await safe_answer(call)
    if not is_admin(call.from_user.id, ADMIN_USER_ID):
        await call.message.answer("Эта команда доступна только администратору.")
        return
    leads = load_json_list(LEADS_FILE)
    if not leads:
        await call.message.answer("Пока нет записей.", reply_markup=admin_menu_kb())
        return
    lines = ["Последние записи:"]
    for idx, lead in enumerate(leads[-10:], 1):
        lines.append(f"{idx}. {lead.get('slot', '-')} | {lead.get('service', '-')} | {lead.get('name', '-')}")
    await call.message.answer("\n".join(lines), reply_markup=admin_menu_kb())


@dp.callback_query(F.data == "admin_show_blocked")
async def admin_show_blocked(call: CallbackQuery):
    await safe_answer(call)
    if not is_admin(call.from_user.id, ADMIN_USER_ID):
        await call.message.answer("Эта команда доступна только администратору.")
        return
    blocked = sorted(load_json_list(BLOCKED_SLOTS_FILE))
    if not blocked:
        await call.message.answer("Нет заблокированных временных слотов.", reply_markup=admin_menu_kb())
        return
    await call.message.answer("Заблокированные слоты:\n" + "\n".join(f"- {item}" for item in blocked[-20:]), reply_markup=admin_menu_kb())


@dp.callback_query(F.data == "admin_block_slot")
async def admin_block_slot(call: CallbackQuery, state: FSMContext):
    await safe_answer(call)
    if not is_admin(call.from_user.id, ADMIN_USER_ID):
        await call.message.answer("Эта команда доступна только администратору.")
        return
    await state.set_state(AdminForm.waiting_block_slot)
    await call.message.answer("Отправьте слот в формате ДД.ММ ЧЧ:ММ или ДД.ММ", reply_markup=back_menu_kb("go_menu"))


@dp.callback_query(F.data == "admin_unblock_slot")
async def admin_unblock_slot(call: CallbackQuery, state: FSMContext):
    await safe_answer(call)
    if not is_admin(call.from_user.id, ADMIN_USER_ID):
        await call.message.answer("Эта команда доступна только администратору.")
        return
    await state.set_state(AdminForm.waiting_unblock_slot)
    await call.message.answer("Отправьте слот в формате ДД.ММ ЧЧ:ММ или ДД.ММ", reply_markup=back_menu_kb("go_menu"))


@dp.callback_query(F.data == "admin_create_booking")
async def admin_create_booking(call: CallbackQuery, state: FSMContext):
    await safe_answer(call)
    if not is_admin(call.from_user.id, ADMIN_USER_ID):
        await call.message.answer("Эта команда доступна только администратору.")
        return
    await state.set_state(AdminForm.waiting_create_name)
    await call.message.answer("Введите имя клиента:", reply_markup=back_menu_kb("go_menu"))


@dp.callback_query(F.data == "restart_booking")
async def restart_booking(call: CallbackQuery, state: FSMContext):
    await safe_answer(call)
    clear_user_progress(call.from_user.id)
    await state.clear()
    await call.message.answer("Запись сброшена.", reply_markup=main_menu_kb())


@dp.callback_query(F.data == "resume_booking")
async def resume_booking(call: CallbackQuery, state: FSMContext):
    await safe_answer(call)
    progress = get_user_progress(call.from_user.id)
    if not progress:
        await call.message.answer("Незавершённая запись не найдена.", reply_markup=main_menu_kb())
        return
    step = progress.get("step")
    payload = progress.get("payload", {})
    await state.update_data(**payload)
    if step == "service":
        await state.set_state(LeadForm.service)
        await call.message.answer("Ниже вы можете выбрать удобную длительность консультации:", reply_markup=service_kb())
        return
    if step == "name":
        await state.set_state(LeadForm.name)
        await call.message.answer("Как я могу к вам обращаться?", reply_markup=back_menu_kb("back_to_service"))
        return
    if step == "request":
        await state.set_state(LeadForm.request)
        await call.message.answer("Коротко опишите ваш запрос 🔎\nЧто сейчас беспокоит и каких изменений вы хотели бы достичь? Если пока нет чёткого запроса, просто отправьте любой символ.", reply_markup=back_menu_kb("back_to_name"))
        return
    if step == "timezone":
        await state.set_state(LeadForm.timezone)
        await call.message.answer("Выберите ваш часовой пояс:", reply_markup=timezone_kb())
        return
    if step == "pick_slot":
        await state.set_state(LeadForm.pick_slot)
        await call.message.answer("Выберите удобное время:", reply_markup=slots_kb())
        return
    if step == "payment_method":
        await state.set_state(LeadForm.payment_method)
        await call.message.answer("Выберите способ оплаты:", reply_markup=payment_method_kb(payload.get("service_code", "svc_50")))
        return
    if step == "waiting_payment":
        await state.set_state(LeadForm.waiting_payment)
        await send_payment_invoice(call.message.chat.id, payload)
        return
    if step == "card_contact":
        await state.set_state(LeadForm.card_contact)
        await call.message.answer(f"Для оплаты картой напишите @{AMIR_USERNAME}", reply_markup=card_payment_kb())
        return
    await call.message.answer("Continue booking.", reply_markup=main_menu_kb())


@dp.callback_query(F.data == "start_booking")
async def cb_start_booking(call: CallbackQuery, state: FSMContext):
    await safe_answer(call)
    progress = get_user_progress(call.from_user.id)
    if progress and progress.get("step") in {"service", "name", "request", "timezone", "pick_slot", "payment_method", "waiting_payment", "card_contact"}:
        await call.message.answer("У вас есть незавершённая запись. Выберите, что сделать дальше:", reply_markup=resume_menu_kb())
        return
    await state.set_state(LeadForm.service)
    set_user_progress(call.from_user.id, "service", {})
    try:
        await call.message.answer_photo(FSInputFile(PHOTO_PATH))
    except FileNotFoundError:
        pass
    await call.message.answer("Выберите длительность консультации:", reply_markup=service_kb())


@dp.callback_query(LeadForm.service, F.data.startswith("svc_"))
async def on_service(call: CallbackQuery, state: FSMContext):
    await safe_answer(call)
    service_name, service_price = _service_map().get(call.data, ("-", 0))
    await state.update_data(service_code=call.data, service=service_name, stars_amount=service_price, invoice_payload=f"booking:{call.data}", paid=False)
    data = await state.get_data()
    set_user_progress(call.from_user.id, "name", dict(data))
    await state.set_state(LeadForm.name)
    await call.message.answer("Как я могу к вам обращаться?", reply_markup=back_menu_kb("back_to_service"))


@dp.message(AdminForm.waiting_block_slot)
async def admin_block_slot_input(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id, ADMIN_USER_ID):
        await message.answer("Эта команда доступна только администратору.")
        return
    slot = normalize_slot(message.text)
    add_blocked_slot(slot)
    await message.answer(f"Blocked: {slot}", reply_markup=admin_menu_kb())
    await state.clear()


@dp.message(AdminForm.waiting_unblock_slot)
async def admin_unblock_slot_input(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id, ADMIN_USER_ID):
        await message.answer("Эта команда доступна только администратору.")
        return
    slot = normalize_slot(message.text)
    remove_blocked_slot(slot)
    await message.answer(f"Opened: {slot}", reply_markup=admin_menu_kb())
    await state.clear()


@dp.message(AdminForm.waiting_create_name)
async def admin_create_name_input(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id, ADMIN_USER_ID):
        await message.answer("Эта команда доступна только администратору.")
        return
    await state.update_data(admin_new_name=message.text.strip())
    await state.set_state(AdminForm.waiting_create_service)
    kb = InlineKeyboardBuilder()
    kb.button(text="Intro session 60 min", callback_data="admin_svc_50")
    kb.button(text="Intro session 90 min", callback_data="admin_svc_30")
    kb.button(text="Home", callback_data="go_menu")
    kb.adjust(1)
    await message.answer("Choose booking type:", reply_markup=kb.as_markup())


@dp.callback_query(AdminForm.waiting_create_service, F.data.startswith("admin_svc_"))
async def admin_create_service_pick(call: CallbackQuery, state: FSMContext):
    await safe_answer(call)
    if not is_admin(call.from_user.id, ADMIN_USER_ID):
        await call.message.answer("Эта команда доступна только администратору.")
        return
    service_map = {"admin_svc_50": "Intro session 60 min", "admin_svc_30": "Intro session 90 min"}
    await state.update_data(admin_new_service=service_map.get(call.data, "-"))
    await state.set_state(AdminForm.waiting_create_slot)
    await call.message.answer("Enter slot DD.MM HH:MM", reply_markup=back_menu_kb("go_menu"))


@dp.message(AdminForm.waiting_create_slot)
async def admin_create_slot_input(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id, ADMIN_USER_ID):
        await message.answer("Эта команда доступна только администратору.")
        return
    slot = normalize_slot(message.text)
    if parse_slot_to_dt(slot) is None:
        await message.answer("Неверный формат времени.")
        return
    if not await reserve_slot(slot):
        await message.answer("Неверный формат времени.")
        return
    data = await state.get_data()
    lead = {
        "ts": datetime.now(TZ).isoformat(timespec="seconds"),
        "name": data.get("admin_new_name", "-"),
        "request": "Created by admin",
        "client_tz": TIMEZONE_NAME,
        "service": data.get("admin_new_service", "-"),
        "slot": slot,
        "payment_method": "admin_manual",
        "tg_username": None,
        "tg_id": None,
        "created_by_admin": True,
        "reminded_1h": False,
    }
    append_lead_to_file(lead)
    await message.answer(f"Created: {lead['name']} | {lead['service']} | {slot}", reply_markup=admin_menu_kb())
    await state.clear()


@dp.callback_query(F.data == "admin_stats")
async def admin_stats(call: CallbackQuery):

    if not is_admin(call.from_user.id, ADMIN_USER_ID):
        return

    users = get_users_count()

    await call.message.answer(
        f"📊 Статистика бота\n\n"
        f"Всего пользователей: {users}"
    )

#------------------------------------------------------------------------------------------------
#------------------------------------------------------------------------------------------------
#------------------------------------------------------------------------------------------------
#------------------------------------------------------------------------------------------------
#------------------------------------------------------------------------------------------------


@dp.message(F.text.in_({"/start", "start"}))
async def start(message: Message, state: FSMContext):

    add_user(message.from_user.id)

    await state.clear()
    progress = get_user_progress(message.from_user.id)
    if progress and progress.get("step") in {"service", "name", "request", "timezone", "pick_slot", "payment_method", "waiting_payment", "card_contact"}:
        await message.answer("У вас есть незавершённая запись.", reply_markup=resume_menu_kb())
        return
    await message.answer("Выберите, что вас интересует:", reply_markup=main_menu_kb())

@dp.callback_query(F.data == "go_menu")
async def go_menu(call: CallbackQuery, state: FSMContext):
    await safe_answer(call)
    await state.clear()
    await call.message.answer("Выберите, что вас интересует:", reply_markup=main_menu_kb())


@dp.callback_query(F.data == "show_price")
async def cb_show_price(call: CallbackQuery):
    await safe_answer(call)
    text = (
        "🔬 Я работаю по разным методикам и форматам, потому что каждый запрос требует своего уровня глубины и своего подхода.\n"
        "📃 В файле ниже вы найдёте форматы работы, программы и стоимость.\n"
        "Если вы не уверены, какой формат подойдёт именно вам, рекомендую начать с вводной консультации.\n"
        "На ней мы разберём ваш запрос и определим наиболее эффективную стратегию работы."
    )
    await call.message.answer(text)
    try:
        pdf = FSInputFile(PRICE_PDF_PATH)
        await call.message.answer_document(pdf)
    except FileNotFoundError:
        await call.message.answer(f"Не нашёл файл прайса: {PRICE_PDF_PATH}\nПоложите PDF рядом с bot_mvp.py.")
    await call.message.answer("Выберите, что вас интересует:", reply_markup=after_price_kb())


@dp.callback_query(F.data == "show_contacts")
async def show_contacts(call: CallbackQuery):
    await safe_answer(call)
    text = (
        f"Напишите Амиру: @{AMIR_USERNAME}\n"
        "Он лично разберётся с вашим вопросом.\n\n"
        "Или воспользуйтесь кнопками ниже ↓"
    )
    await call.message.answer(text, reply_markup=back_menu_kb())



@dp.callback_query(F.data == "show_podcast")
async def show_podcast(call: CallbackQuery):
    await safe_answer(call)

    text = (
        "🎙️ Тайное Государство: Иллюзия\n"
        "«Большинство людей не спят. Они просто выбрали не видеть»\n\n"
        "Ты живёшь привычной жизнью, но внутри ощущаешь трещину?\n"
        "Этот выпуск для тех, кто готов смотреть правде в глаза.\n"
        "Мы разбираем, как иллюзии создают стабильность, почему повторяются сценарии, "
        "и что происходит, когда старая реальность перестаёт держать форму.\n\n"
        "Слушать выпуск ↓"
    )

    kb = InlineKeyboardBuilder()
    kb.button(text="🎧 Слушать подкаст", url=PODCAST_URL)
    kb.button(text="⬅️ Назад", callback_data="go_menu")
    kb.adjust(1)

    await call.message.answer(text, reply_markup=kb.as_markup())

@dp.callback_query(F.data == "ask_question")
async def ask_question_start(call: CallbackQuery, state: FSMContext):
    await safe_answer(call)
    await state.set_state(LeadForm.ask_question)
    await call.message.answer("Отправьте вопрос одним сообщением, и Амир свяжется с вами лично, чтобы ответить.", reply_markup=back_menu_kb())


@dp.message(LeadForm.ask_question)
async def ask_question_input(message: Message, state: FSMContext):
    question = (message.text or "").strip()
    if len(question) < 3:
        await message.answer("Опишите вопрос немного подробнее.")
        return
    await bot.send_message(chat_id=ADMIN_CHAT_ID, text=f"Question from bot\nUser: @{message.from_user.username if message.from_user.username else '-'} | ID {message.from_user.id}\n{question}")
    await state.clear()
    await message.answer(f"Вопрос отправлен. Вы также можете написать @{AMIR_USERNAME}", reply_markup=main_menu_kb())


@dp.message(LeadForm.name)
async def on_name(message: Message, state: FSMContext):
    await state.update_data(name=message.text.strip())
    data = await state.get_data()
    set_user_progress(message.from_user.id, "request", dict(data))
    await state.set_state(LeadForm.request)
    await message.answer("Коротко опишите ваш запрос 🔎\nЧто сейчас беспокоит и каких изменений вы хотели бы достичь? Если пока нет чёткого запроса, просто отправьте любой символ.", reply_markup=back_menu_kb("back_to_name"))


@dp.message(LeadForm.request)
async def on_request(message: Message, state: FSMContext):
    await state.update_data(request=message.text.strip())
    data = await state.get_data()
    set_user_progress(message.from_user.id, "timezone", dict(data))
    await state.set_state(LeadForm.timezone)
    await message.answer("Выберите ваш часовой пояс:", reply_markup=timezone_kb())


@dp.callback_query(LeadForm.timezone, F.data.startswith("tz_"))
async def on_timezone(call: CallbackQuery, state: FSMContext):
    await safe_answer(call)
    tz_map = {"tz_MSK": "MSK (UTC+3)", "tz_DXB": "Dubai (UTC+4)"}
    await state.update_data(client_tz=tz_map.get(call.data, "-"))
    current = await state.get_data()
    set_user_progress(call.from_user.id, "pick_slot", dict(current))
    await state.set_state(LeadForm.pick_slot)
    await call.message.answer("Выберите удобное время:", reply_markup=slots_kb())


@dp.callback_query(F.data == "back_to_service")
async def back_to_service(call: CallbackQuery, state: FSMContext):
    await safe_answer(call)
    await state.set_state(LeadForm.service)
    await call.message.answer("Выберите длительность консультации:", reply_markup=service_kb())


@dp.callback_query(F.data == "back_to_name")
async def back_to_name(call: CallbackQuery, state: FSMContext):
    await safe_answer(call)
    await state.set_state(LeadForm.name)
    current = await state.get_data()
    set_user_progress(call.from_user.id, "name", dict(current))
    await call.message.answer("Как я могу к вам обращаться?", reply_markup=back_menu_kb("back_to_service"))


@dp.callback_query(F.data == "back_to_request")
async def back_to_request(call: CallbackQuery, state: FSMContext):
    await safe_answer(call)
    await state.set_state(LeadForm.request)
    current = await state.get_data()
    set_user_progress(call.from_user.id, "request", dict(current))
    await call.message.answer("Опишите ваш запрос.", reply_markup=back_menu_kb("back_to_name"))


@dp.callback_query(F.data == "back_to_timezone")
async def back_to_timezone(call: CallbackQuery, state: FSMContext):
    await safe_answer(call)
    await state.set_state(LeadForm.timezone)
    current = await state.get_data()
    set_user_progress(call.from_user.id, "timezone", dict(current))
    await call.message.answer("Выберите ваш часовой пояс:", reply_markup=timezone_kb())


@dp.callback_query(LeadForm.pick_slot, F.data.startswith("slot|"))
async def pick_slot(call: CallbackQuery, state: FSMContext):
    slot = normalize_slot(call.data.split("|", 1)[1])
    if slot in get_booked_slots() or slot in get_blocked_slots():
        await safe_answer(call, "Slot unavailable", show_alert=True)
        await call.message.answer("Неверный формат времени.", reply_markup=slots_kb())
        return
    await safe_answer(call, "Accepted")
    await state.update_data(slot=slot)
    current = await state.get_data()
    set_user_progress(call.from_user.id, "payment_method", dict(current))
    await state.set_state(LeadForm.payment_method)
    await call.message.answer("Выберите способ оплаты:", reply_markup=payment_method_kb(current.get("service_code", "svc_50")))


@dp.callback_query(LeadForm.pick_slot, F.data == "slot_custom")
async def slot_custom(call: CallbackQuery, state: FSMContext):
    await safe_answer(call)
    await state.set_state(LeadForm.custom_slot)
    await call.message.answer("Отправьте удобное время в формате ДД.ММ ЧЧ:ММ", reply_markup=back_menu_kb("back_to_pick_slot"))


@dp.message(LeadForm.custom_slot)
async def pick_slot_text(message: Message, state: FSMContext):
    slot = normalize_slot(message.text.strip())
    if parse_slot_to_dt(slot) is None:
        await message.answer("Неверный формат времени.")
        return
    await state.update_data(slot=slot)
    current = await state.get_data()
    set_user_progress(message.from_user.id, "payment_method", dict(current))
    await state.set_state(LeadForm.payment_method)
    await message.answer("Выберите способ оплаты:", reply_markup=payment_method_kb(current.get("service_code", "svc_50")))


@dp.callback_query(F.data == "back_to_pick_slot")
async def back_to_pick_slot(call: CallbackQuery, state: FSMContext):
    await safe_answer(call)
    await state.set_state(LeadForm.pick_slot)
    current = await state.get_data()
    set_user_progress(call.from_user.id, "pick_slot", dict(current))
    await call.message.answer("Выберите удобное время:", reply_markup=slots_kb())


@dp.callback_query(F.data == "back_to_payment_method")
async def back_to_payment_method(call: CallbackQuery, state: FSMContext):
    await safe_answer(call)
    current = await state.get_data()
    set_user_progress(call.from_user.id, "payment_method", dict(current))
    await state.set_state(LeadForm.payment_method)
    await call.message.answer("Выберите способ оплаты:", reply_markup=payment_method_kb(current.get("service_code", "svc_50")))


@dp.callback_query(LeadForm.payment_method, F.data.startswith("pay_stars|"))
async def pay_stars(call: CallbackQuery, state: FSMContext):
    await safe_answer(call)
    service_code = call.data.split("|", 1)[1]
    data = await state.get_data()
    slot = normalize_slot(data.get("slot", ""))
    if parse_slot_to_dt(slot) is None:
        await call.message.answer("Неверный формат времени.")
        return
    if slot in get_booked_slots() or slot in get_blocked_slots():
        await call.message.answer("Неверный формат времени.", reply_markup=slots_kb())
        return
    service_name = data.get("service") or get_service_title(service_code)
    service_price = int(data.get("stars_amount", 1))
    payload = data.get("invoice_payload") or f"booking:{service_code}"
    await state.update_data(payment_method="stars", service_code=service_code, service=service_name, stars_amount=service_price, invoice_payload=payload)
    current = await state.get_data()
    set_user_progress(call.from_user.id, "waiting_payment", dict(current))
    await state.set_state(LeadForm.waiting_payment)
    await send_payment_invoice(call.message.chat.id, current)


@dp.callback_query(LeadForm.payment_method, F.data.startswith("pay_card|"))
async def pay_card(call: CallbackQuery, state: FSMContext):
    await safe_answer(call)
    service_code = call.data.split("|", 1)[1]
    data = await state.get_data()
    service_name = data.get("service") or get_service_title(service_code)
    await state.update_data(payment_method="card_manual", service_code=service_code, service=service_name, paid=False)
    current = await state.get_data()
    set_user_progress(call.from_user.id, "card_contact", dict(current))
    await state.set_state(LeadForm.card_contact)
    admin_text = (
        "Card payment request\n"
        f"Name: {current.get('name', '-')}\n"
        f"Request: {current.get('request', '-')}\n"
        f"TZ: {current.get('client_tz', '-')}\n"
        f"Service: {current.get('service', '-')}\n"
        f"Time: {current.get('slot', '-')}\n"
        f"TG: @{call.from_user.username if call.from_user.username else '-'} | ID {call.from_user.id}"
    )
    try:
        await bot.send_message(chat_id=ADMIN_CHAT_ID, text=admin_text)
    except Exception as e:
        print("Admin message error:", e)
    await call.message.answer(f"Для оплаты картой напишите @{AMIR_USERNAME}", reply_markup=card_payment_kb())


@dp.pre_checkout_query()
async def process_pre_checkout_query(pre_checkout_query: PreCheckoutQuery):
    await bot.answer_pre_checkout_query(pre_checkout_query.id, ok=True)


@dp.message(F.successful_payment)
async def successful_payment_handler(message: Message, state: FSMContext):
    payment = message.successful_payment
    data = await state.get_data()
    if not payment or payment.currency != "XTR":
        return
    expected_payload = data.get("invoice_payload")
    if expected_payload and payment.invoice_payload != expected_payload:
        await message.answer("Ошибка проверки платежа.")
        return
    await state.update_data(telegram_payment_charge_id=payment.telegram_payment_charge_id, total_amount=payment.total_amount, paid=True, payment_method="stars")
    await finalize_lead(message, message.from_user, state)


async def finalize_lead(message_obj, tg_user, state: FSMContext):
    data = await state.get_data()
    slot = normalize_slot(data.get("slot", ""))
    if not slot or parse_slot_to_dt(slot) is None:
        await message_obj.answer("Неверный формат времени.")
        return
    if not await reserve_slot(slot):
        await message_obj.answer("Неверный формат времени.", reply_markup=slots_kb())
        return
    lead = {
        "ts": datetime.now(TZ).isoformat(timespec="seconds"),
        "name": data.get("name"),
        "request": data.get("request"),
        "client_tz": data.get("client_tz"),
        "service": data.get("service"),
        "slot": slot,
        "payment_method": data.get("payment_method"),
        "tg_username": tg_user.username,
        "tg_id": tg_user.id,
        "reminded_1h": False,
    }
    append_lead_to_file(lead)
    clear_user_progress(tg_user.id)
    await bot.send_message(chat_id=ADMIN_CHAT_ID, text=f"New booking\nName: {lead['name']}\nTime: {lead['slot']}")
    await message_obj.answer("Запись успешно создана.", reply_markup=back_menu_kb())
    await state.clear()


@dp.message()
async def fallback(message: Message, state: FSMContext):
    current_state = await state.get_state()
    if current_state is None:
        await message.answer("Пожалуйста используйте кнопки меню.", reply_markup=main_menu_kb())
        return
    await message.answer("Reply in current step or use menu buttons.", reply_markup=back_menu_kb())


async def reminder_loop():
    while True:
        try:
            leads = load_json_list(LEADS_FILE)
            now = datetime.now(TZ)
            changed = False
            for lead in leads:
                slot = normalize_slot(lead.get("slot", ""))
                if not slot or lead.get("reminded_1h"):
                    continue
                slot_dt = parse_slot_to_dt(slot)
                if slot_dt is None:
                    continue
                diff = slot_dt - now
                if 0 < diff.total_seconds() <= 3600:
                    await bot.send_message(chat_id=ADMIN_CHAT_ID, text=f"Reminder in one hour\nName: {lead.get('name', '-')}\nTime: {slot}")
                    lead["reminded_1h"] = True
                    changed = True
            if changed:
                save_json_list(LEADS_FILE, leads)
        except Exception:
            import logging
            logging.exception("Reminder loop failed")
        await asyncio.sleep(REMINDER_CHECK_SECONDS)


@dp.callback_query(LeadForm.payment_method, F.data.startswith("pay_card|"))
async def pay_card(call: CallbackQuery, state: FSMContext):

    await safe_answer(call)

    service_code = call.data.split("|", 1)[1]

    data = await state.get_data()

    service_name = data.get("service") or get_service_title(service_code)

    await state.update_data(
        payment_method="card_manual",
        service_code=service_code,
        service=service_name,
        paid=False,
    )

    current = await state.get_data()

    set_user_progress(call.from_user.id, "card_contact", dict(current))

    await state.set_state(LeadForm.card_contact)

    admin_text = (
        "💳 Запрос оплаты картой\n\n"
        f"Имя: {current.get('name', '-')}\n"
        f"Запрос: {current.get('request', '-')}\n"
        f"Часовой пояс: {current.get('client_tz', '-')}\n"
        f"Услуга: {current.get('service', '-')}\n"
        f"Время: {current.get('slot', '-')}\n\n"
        f"TG: @{call.from_user.username if call.from_user.username else '-'} | ID {call.from_user.id}"
    )

    await bot.send_message(
        chat_id=ADMIN_CHAT_ID,
        text=admin_text
    )

    await call.message.answer(
        f"Для оплаты картой напишите @{AMIR_USERNAME}.\n\n"
        "Он отправит вам реквизиты и подтвердит оплату.",
        reply_markup=card_payment_kb(),
    )







































