from aiogram.fsm.state import State, StatesGroup


class WorkPost(StatesGroup):
    waiting_content = State()
    confirming = State()
