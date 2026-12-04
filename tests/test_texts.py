from bot import texts


def test_welcome_contains_directions() -> None:
    assert "GREEN PROJECT" in texts.WELCOME
    assert "Heleket REF" in texts.WELCOME
    assert "подать заявку" == texts.APPLY_BUTTON


def test_form_is_single_admin_field() -> None:
    assert "анкету ниже" in texts.APPLICATION_FORM.lower()
    assert "1) Возраст" in texts.APPLICATION_FORM
    assert "application_form" in texts.TEXT_KEYS
    assert "application_form_intro" not in texts.TEXT_KEYS


def test_already_submitted_copy() -> None:
    assert "уже была отправлена" in texts.ALREADY_SUBMITTED
    assert "не более часа" in texts.ALREADY_SUBMITTED


def test_success_copy() -> None:
    assert "Заявка успешно отправлена" in texts.APPLICATION_SUCCESS


def test_button_keys_are_editable() -> None:
    assert texts.is_button_key("apply_button")
    assert texts.is_button_key("btn_profile")
    assert texts.is_button_key("btn_dir_heleket")
    assert texts.is_button_key("btn_contact_papanya")
    assert not texts.is_button_key("welcome")
    assert "btn_profile" in texts.TEXT_KEYS
    assert texts.TEXT_KEYS["btn_profile"][1] == "👤 Профиль"
