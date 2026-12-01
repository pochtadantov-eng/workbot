from __future__ import annotations

from bot.content_format import StageContent
from bot.db import ApplicationStore


async def build_application_form_message(store: ApplicationStore) -> StageContent:
    """Single questionnaire message shown after «подать заявку»."""
    return await store.get_stage("application_form")
