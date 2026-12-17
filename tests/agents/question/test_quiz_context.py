"""Regression checks for context-aware local quiz generation."""

from __future__ import annotations

from cuneifox.agents.question.capability import (
    _build_fast_quiz_payload,
    _is_generic_quiz_request,
    _recent_quiz_parts,
)
from cuneifox.core.context import UnifiedContext


def test_generic_quiz_prompts_are_distinguished_from_topics() -> None:
    assert _is_generic_quiz_request("quiz me")
    assert _is_generic_quiz_request("make a quiz")
    assert _is_generic_quiz_request("start")
    assert _is_generic_quiz_request("考考我")
    assert not _is_generic_quiz_request("quiz me on basic algebra")
    assert not _is_generic_quiz_request("make a quiz about limits")


def test_recent_quiz_parts_skip_failed_turns_and_generic_requests() -> None:
    context = UnifiedContext(
        conversation_history=[
            {"role": "user", "content": "the topic is basic algebra"},
            {
                "role": "assistant",
                "content": "A key idea in basic algebra is solving for a variable.",
            },
            {"role": "user", "content": "quiz me"},
            {
                "role": "assistant",
                "content": (
                    "⚠ RuntimeError: Quiz planning produced no usable question "
                    "templates, so there is nothing to build a quiz from."
                ),
            },
        ]
    )

    material, headline = _recent_quiz_parts(context, "")

    assert "solving for a variable" in material
    assert "runtimeerror" not in material.lower()
    assert headline == "A key idea in basic algebra is solving for a variable."


def test_fast_quiz_payload_shape_matches_the_chat_quiz_consumer() -> None:
    payload = _build_fast_quiz_payload(
        {
            "title": "Algebra check",
            "questions": [
                {
                    "question_id": "q_1",
                    "question_type": "fill_in_blank",
                    "question": "If x + 2 = 5, then x = ____.",
                    "correct_answer": "3",
                    "explanation": "Subtract 2 from both sides to find x = 3.",
                    "difficulty": "easy",
                }
            ],
        },
        requested=1,
        difficulty="mixed",
        fallback_title="basic algebra",
    )

    assert payload["mode"] == "custom"
    assert payload["response"] == "Algebra check"
    qa_pair = payload["summary"]["results"][0]["qa_pair"]
    assert qa_pair["question_id"] == "q_1"
    assert qa_pair["question_type"] == "fill_in_blank"
    assert qa_pair["correct_answer"] == "3"
    assert qa_pair["concentration"] == "Algebra check"
