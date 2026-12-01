from __future__ import annotations

from bot.content_format import StageContent
from bot.db import ApplicationStore


async def build_application_form_message(store: ApplicationStore) -> StageContent:
    """Combine intro + form into one message for the apply button."""
    intro = await store.get_stage("application_form_intro")
    form = await store.get_stage("application_form")

    parts = [part.strip() for part in (intro.text, form.text) if part and part.strip()]
    text = "\n\n".join(parts)

    # Prefer media attached to the form body, otherwise intro media.
    if form.has_media:
        return StageContent(
            key="application_form_combined",
            text=text,
            media_type=form.media_type,
            media_file_id=form.media_file_id,
        )
    if intro.has_media:
        return StageContent(
            key="application_form_combined",
            text=text,
            media_type=intro.media_type,
            media_file_id=intro.media_file_id,
        )
    return StageContent(key="application_form_combined", text=text)
