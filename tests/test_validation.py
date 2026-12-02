from bot.validation import count_answer_lines, has_complete_answers


def test_requires_three_non_empty_lines() -> None:
    assert has_complete_answers("5") is False
    assert has_complete_answers("19\n3 часа") is False
    assert has_complete_answers("19\n3 часа\nДа") is True
    assert has_complete_answers("19\n\n3 часа\n\nДа") is True
    assert count_answer_lines("a\n \nb\nc") == 3
