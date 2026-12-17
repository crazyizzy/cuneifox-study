"""Fill-in-the-blank answers must agree with their own explanation."""

from __future__ import annotations

from cuneifox.services.quiz_studio.generator import _normalize_question


def test_fill_in_blank_answer_must_be_restated_in_the_explanation() -> None:
    question, problems = _normalize_question(
        {
            "type": "fill_in_blank",
            "question": "If x + 2 = 5, then x = ____.",
            "correct_answer": "4",
            "explanation": "Subtract 2 from both sides to find x = 3.",
        },
        index=1,
        quiz_difficulty="mixed",
        allowed_types=["fill_in_blank"],
    )
    assert question is None
    assert problems and "not restated" in problems[0]

    question, problems = _normalize_question(
        {
            "type": "fill_in_blank",
            "question": "If x + 2 = 5, then x = ____.",
            "correct_answer": "3",
            "explanation": "Subtract 2 from both sides to find x = 3.",
            "difficulty": "easy",
        },
        index=1,
        quiz_difficulty="mixed",
        allowed_types=["fill_in_blank"],
    )
    assert question is not None, problems
    assert question["question_type"] == "fill_in_blank"
    assert question["correct_answer"] == "3"
