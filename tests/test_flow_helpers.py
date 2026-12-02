from datetime import UTC, datetime

from aiogram.types import Chat, Message, User

from bot.handlers.application import _full_name


def _message(user: User) -> Message:
    return Message(
        message_id=1,
        date=datetime.now(UTC),
        chat=Chat(id=1, type="private"),
        from_user=user,
    )


def test_full_name_prefers_first_last() -> None:
    user = User(id=1, is_bot=False, first_name="Иван", last_name="Петров", username="ivan")
    assert _full_name(_message(user)) == "Иван Петров"


def test_full_name_falls_back_to_username() -> None:
    user = User(id=2, is_bot=False, first_name="Nick", username="only_nick")
    assert _full_name(_message(user)) == "Nick"
