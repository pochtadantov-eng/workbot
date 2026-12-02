from __future__ import annotations

from bot.content_format import StageContent
from bot.db import ApplicationStore


async def build_application_form_messages(store: ApplicationStore) -> list[StageContent]:
    """All questionnaire messages shown after «подать заявку»."""
    return await store.list_stage_messages("application_form")
