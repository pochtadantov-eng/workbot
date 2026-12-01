from bot import texts


def test_welcome_contains_directions() -> None:
    assert "GREEN PROJECT" in texts.WELCOME
    assert "Heleket REF" in texts.WELCOME
    assert "подать заявку" == texts.APPLY_BUTTON


def test_already_submitted_copy() -> None:
    assert "уже была отправлена" in texts.ALREADY_SUBMITTED
    assert "не более часа" in texts.ALREADY_SUBMITTED


def test_success_copy() -> None:
    assert "Заявка успешно отправлена" in texts.APPLICATION_SUCCESS
