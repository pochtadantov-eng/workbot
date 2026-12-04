from aiogram.fsm.state import State, StatesGroup


class ApplicationForm(StatesGroup):
    waiting_answers = State()


class AdminEdit(StatesGroup):
    waiting_text = State()
    waiting_delay = State()


class AdminMemberEdit(StatesGroup):
    waiting_member = State()
    waiting_earned = State()
    waiting_percent = State()
    waiting_topup = State()
