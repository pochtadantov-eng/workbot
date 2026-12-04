from aiogram import Router

from bot.handlers.admin import router as admin_router
from bot.handlers.admin_members import router as admin_members_router
from bot.handlers.application import router as application_router
from bot.handlers.member import router as member_router
from bot.handlers.start import router as start_router


def build_router() -> Router:
    root = Router(name="root")
    root.include_router(admin_router)
    root.include_router(admin_members_router)
    root.include_router(member_router)
    root.include_router(start_router)
    root.include_router(application_router)
    return root
