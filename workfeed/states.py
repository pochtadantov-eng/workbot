from aiogram.fsm.state import State, StatesGroup


class WorkfeedSettings(StatesGroup):
    waiting_interval = State()
    waiting_default_limits = State()
    waiting_vip_daily = State()
    waiting_user_limits = State()
    waiting_vip_amounts = State()
    waiting_worker_amounts = State()
    waiting_template = State()
