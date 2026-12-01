from aiogram.fsm.state import State, StatesGroup


class ApplicationForm(StatesGroup):
    waiting_source = State()
    waiting_answers = State()


class AdminEdit(StatesGroup):
    waiting_text = State()
