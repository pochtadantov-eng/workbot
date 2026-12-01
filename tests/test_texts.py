from bot import texts


def test_welcome_contains_directions() -> None:
    assert "GREEN PROJECT" in texts.WELCOME
    assert "Heleket REF" in texts.WELCOME
    assert "подать заявку" == texts.APPLY_BUTTON


def test_form_is_split_into_intro_and_body() -> None:
    assert "анкету ниже" in texts.APPLICATION_FORM_INTRO.lower()
    assert texts.APPLICATION_FORM.startswith("1) Возраст")
    assert "application_form_intro" in texts.TEXT_KEYS


def test_already_submitted_copy() -> None:
    assert "уже была отправлена" in texts.ALREADY_SUBMITTED
    assert "не более часа" in texts.ALREADY_SUBMITTED


def test_success_copy() -> None:
    assert "Заявка успешно отправлена" in texts.APPLICATION_SUCCESS
