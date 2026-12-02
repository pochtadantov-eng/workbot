from __future__ import annotations

REQUIRED_ANSWER_LINES = 3


def count_answer_lines(text: str) -> int:
    return len([line for line in text.splitlines() if line.strip()])


def has_complete_answers(text: str, required: int = REQUIRED_ANSWER_LINES) -> bool:
    return count_answer_lines(text) >= required
