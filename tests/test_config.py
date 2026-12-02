from bot.config import Settings


def test_is_admin_by_id_and_username() -> None:
    settings = Settings(
        bot_token="x",
        admin_ids=frozenset({8557314630}),
        admin_usernames=frozenset({"kopimastera"}),
        database_path=__import__("pathlib").Path("data/x.db"),
    )
    assert settings.is_admin(8557314630, None) is True
    assert settings.is_admin(1, "kopimastera") is True
    assert settings.is_admin(1, "KopiMastera") is True
    assert settings.is_admin(2, "other") is False
