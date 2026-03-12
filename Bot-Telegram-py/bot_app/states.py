from aiogram.fsm.state import State, StatesGroup


class LeadForm(StatesGroup):
    service = State()
    payment_method = State()
    waiting_payment = State()
    card_contact = State()
    name = State()
    request = State()
    timezone = State()
    pick_slot = State()
    custom_slot = State()
    ask_question = State()


class AdminForm(StatesGroup):
    waiting_block_slot = State()
    waiting_unblock_slot = State()
    waiting_create_name = State()
    waiting_create_service = State()
    waiting_create_slot = State()
