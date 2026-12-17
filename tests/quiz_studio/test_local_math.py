"""Targeted coverage for non-AI local math drills saved through Quiz Studio."""

from __future__ import annotations

import re
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

import pytest

pytest.importorskip("fastapi")

from fastapi import FastAPI
from fastapi.testclient import TestClient

from cuneifox.api.routers import quizzes


def _client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setattr(
        "cuneifox.services.quiz_studio.store.quiz_studio_root",
        lambda: tmp_path / "quiz_studio",
    )

    async def _no_ai(*_args, **_kwargs):
        raise AssertionError("Local math drills must never call AI quiz generation.")

    monkeypatch.setattr(quizzes, "generate_quiz", _no_ai)
    app = FastAPI()
    app.include_router(quizzes.router, prefix="/api/quizzes")
    return TestClient(app)


def _decimal_if_terminating(text: str) -> str:
    value = Fraction(text)
    if value.denominator == 1:
        return str(value.numerator)
    remainder = value.denominator
    for factor in (2, 5):
        while remainder % factor == 0:
            remainder //= factor
    if remainder != 1:
        return text
    decimal = Decimal(value.numerator) / Decimal(value.denominator)
    return format(decimal, "f").rstrip("0").rstrip(".")


def _alternate_answer(answer: str) -> str:
    """Rewrite a reference answer into another form the checker must accept."""
    if answer.endswith("%"):
        return answer[:-1]
    if answer.startswith("x = ") and " or " in answer:
        roots = [part[len("x = ") :] for part in answer.split(" or ")]
        return ", ".join(reversed([_decimal_if_terminating(root) for root in roots]))
    if answer.startswith("x = "):
        return _decimal_if_terminating(answer[len("x = ") :])
    return answer


def test_local_math_endpoint_saves_a_standard_quiz_without_the_llm(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    client = _client(tmp_path, monkeypatch)
    payload = {
        "family": "mixed",
        "num_questions": 8,
        "difficulty": "medium",
        "seed": 424242,
    }
    response = client.post("/api/quizzes/local-math", json=payload)
    assert response.status_code == 201, response.text
    body = response.json()
    quiz_id = body["id"]

    assert body["title"] == "Local math drills: Mixed review"
    assert "Offline math practice" in body["topic"]
    assert "no model calls" in body["topic"]
    assert body["requested_count"] == 8
    assert body["question_count"] == 8
    assert body["difficulty"] == "medium"
    assert body["types"] == ["short_answer"]
    assert "seed 424242" in body["notice"] and "no AI" in body["notice"]
    questions = body["questions"]
    assert [item["question_id"] for item in questions] == [
        f"q_{index}" for index in range(1, 9)
    ]
    assert all(item["question_type"] == "short_answer" for item in questions)
    assert all(item["answer_check"] == "math" for item in questions)
    assert all(item["difficulty"] == "medium" for item in questions)
    assert all(item["correct_answer"] in item["explanation"] for item in questions)

    # Saved through the real QuizStore on disk and readable like any quiz.
    stored = list((tmp_path / "quiz_studio" / "quizzes").glob("*.json"))
    assert len(stored) == 1
    listing = client.get("/api/quizzes").json()
    assert listing["total"] == 1
    assert listing["items"][0]["id"] == quiz_id
    assert "questions" not in listing["items"][0]
    detail = client.get(f"/api/quizzes/{quiz_id}").json()
    assert detail["id"] == quiz_id
    assert detail["questions"] == questions
    assert detail["notice"] == body["notice"]

    # The seed makes the set reproducible; a different seed changes it.
    again = client.post("/api/quizzes/local-math", json=payload)
    assert again.status_code == 201, again.text
    assert again.json()["questions"] == questions
    assert again.json()["id"] != quiz_id
    different = client.post(
        "/api/quizzes/local-math", json={**payload, "seed": 424243}
    )
    assert different.status_code == 201
    assert different.json()["questions"] != questions
    assert len(client.get("/api/quizzes").json()["items"]) == 3


def test_local_math_attempts_grade_equivalent_answer_forms(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    client = _client(tmp_path, monkeypatch)
    response = client.post(
        "/api/quizzes/local-math",
        json={
            "family": "mixed",
            "num_questions": 15,
            "difficulty": "mixed",
            "seed": 5,
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    quiz_id = body["id"]
    assert body["question_count"] == 15

    answers = [
        {
            "question_id": item["question_id"],
            "answer": _alternate_answer(item["correct_answer"]),
        }
        for item in body["questions"]
    ]
    changed = [
        (item, question)
        for item, question in zip(answers, body["questions"])
        if item["answer"] != question["correct_answer"]
    ]
    # Percentages, quadratics and fractional roots all produce a different form.
    assert len(changed) >= 2
    attempt = client.post(f"/api/quizzes/{quiz_id}/attempts", json={"answers": answers})
    assert attempt.status_code == 200, attempt.text
    saved = attempt.json()["attempt"]
    assert saved["score"] == 15 and saved["total"] == 15 and saved["percent"] == 100
    assert all(item["is_correct"] for item in saved["answers"])

    # One wrong answer still counts as wrong; the reference key is unchanged.
    wrong_answers = [dict(item) for item in answers]
    wrong_answers[0]["answer"] = "999999"
    second = client.post(
        f"/api/quizzes/{quiz_id}/attempts", json={"answers": wrong_answers}
    )
    assert second.status_code == 200
    assert second.json()["attempt"]["score"] == 14
    assert second.json()["quiz"]["attempt_count"] == 2
    detail = client.get(f"/api/quizzes/{quiz_id}").json()
    assert [item["question_type"] for item in detail["questions"]] == [
        "short_answer"
    ] * 15
    assert all("answer_check" in item for item in detail["questions"])


def test_local_math_endpoint_validates_and_defaults(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    client = _client(tmp_path, monkeypatch)
    invalid_family = client.post("/api/quizzes/local-math", json={"family": "geometry"})
    assert invalid_family.status_code == 422, invalid_family.text
    for payload in (
        {"difficulty": "impossible"},
        {"num_questions": 0},
        {"num_questions": 16},
        {"seed": -1},
        {"seed": 2**63},
    ):
        response = client.post("/api/quizzes/local-math", json=payload)
        assert response.status_code == 422, (payload, response.text)

    # Omitted fields fall back to mixed/10 questions/medium with a fresh seed.
    defaults = client.post("/api/quizzes/local-math", json={})
    assert defaults.status_code == 201, defaults.text
    default_body = defaults.json()
    assert default_body["title"] == "Local math drills: Mixed review"
    assert default_body["question_count"] == 10
    assert default_body["requested_count"] == 10
    assert default_body["difficulty"] == "medium"
    assert re.search(r"seed \d+", default_body["notice"])

    # Family and difficulty aliases are normalized; mixed difficulty varies levels.
    aliased = client.post(
        "/api/quizzes/local-math",
        json={
            "family": "percent",
            "num_questions": 3,
            "difficulty": "moderate",
            "seed": 11,
        },
    )
    assert aliased.status_code == 201, aliased.text
    aliased_body = aliased.json()
    assert aliased_body["title"] == "Local math drills: Percentages"
    assert aliased_body["difficulty"] == "medium"
    assert all(item["difficulty"] == "medium" for item in aliased_body["questions"])

    # "topic" is accepted as an alias for the family selector.
    via_topic = client.post(
        "/api/quizzes/local-math",
        json={"topic": "arithmetic", "num_questions": 2, "difficulty": "easy", "seed": 2},
    )
    assert via_topic.status_code == 201, via_topic.text
    assert via_topic.json()["title"] == "Local math drills: Arithmetic"

    mixed = client.post(
        "/api/quizzes/local-math",
        json={"family": "mixed", "num_questions": 9, "difficulty": "mixed", "seed": 3},
    )
    assert mixed.status_code == 201, mixed.text
    mixed_body = mixed.json()
    assert mixed_body["difficulty"] == "mixed"
    assert {item["difficulty"] for item in mixed_body["questions"]} == {
        "easy",
        "medium",
        "hard",
    }
    assert mixed_body["question_count"] == 9
