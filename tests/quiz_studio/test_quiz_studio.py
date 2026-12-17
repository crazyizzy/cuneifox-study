"""Targeted coverage for Quiz Studio: persistence, generation repair, REST surface."""

from __future__ import annotations

import asyncio
import contextlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

pytest.importorskip("fastapi")

from fastapi import FastAPI
from fastapi.testclient import TestClient

from cuneifox.api.routers import quizzes
from cuneifox.modules import catalog
from cuneifox.services.quiz_studio import (
    QuizGenerationError,
    QuizRequest,
    QuizStore,
    generate_quiz,
    generator as generator_module,
)


def _questions() -> list[dict]:
    return [
        {
            "question_id": "q_1",
            "question_type": "choice",
            "question": "What is 2 + 2?",
            "options": {"A": "3", "B": "4", "C": "5", "D": "6"},
            "correct_answer": "B",
            "explanation": "Two plus two is four.",
            "difficulty": "easy",
        },
        {
            "question_id": "q_2",
            "question_type": "concept",
            "question": "Water boils at 100 C at sea level.",
            "correct_answer": "true",
            "explanation": "At standard pressure water boils at 100 C.",
            "difficulty": "easy",
        },
        {
            "question_id": "q_3",
            "question_type": "short_answer",
            "question": "What is the capital of France?",
            "correct_answer": "Paris",
            "explanation": "Paris is the capital of France.",
            "difficulty": "easy",
        },
    ]


def test_store_persists_quizzes_and_graded_attempts_across_reloads(tmp_path: Path) -> None:
    root = tmp_path / "quiz_studio"
    store = QuizStore(root)
    record = store.create(
        title="Basics",
        topic="General knowledge",
        difficulty="easy",
        types=["choice", "concept", "short_answer"],
        questions=_questions(),
        requested_count=3,
    )
    quiz_id = record["id"]
    assert (root / "quizzes" / f"{quiz_id}.json").is_file()

    # A fresh instance stands in for a backend restart: the file is the source of truth.
    reloaded = QuizStore(root)
    listing = reloaded.list_summaries()
    assert [item["id"] for item in listing] == [quiz_id]
    assert listing[0]["question_count"] == 3
    assert listing[0]["best"] is None and listing[0]["attempt_count"] == 0

    attempt, summary = reloaded.add_attempt(
        quiz_id,
        [
            {"question_id": "q_1", "answer": "B"},
            {"question_id": "q_2", "answer": "False"},
            {"question_id": "q_3", "answer": "paris"},
            {"question_id": "q_unknown", "answer": "ignored"},
        ],
        duration_seconds=42.0,
    )
    assert attempt["score"] == 2 and attempt["total"] == 3 and attempt["percent"] == 67
    assert attempt["duration_seconds"] == 42.0
    by_id = {answer["question_id"]: answer for answer in attempt["answers"]}
    assert by_id["q_1"]["is_correct"] is True and by_id["q_1"]["correct_answer"] == "B"
    assert by_id["q_2"]["is_correct"] is False and by_id["q_2"]["correct_answer"] == "true"
    assert by_id["q_3"]["is_correct"] is True
    assert "q_unknown" not in by_id
    assert summary["attempt_count"] == 1 and summary["best"]["percent"] == 67
    assert summary["last"]["percent"] == 67

    _second, summary = reloaded.add_attempt(
        quiz_id,
        [
            {"question_id": "q_1", "answer": "4"},  # option text resolves to the same key
            {"question_id": "q_2", "answer": "true"},
            {"question_id": "q_3", "answer": "Paris."},
        ],
        duration_seconds=10.0,
    )
    assert summary["attempt_count"] == 2
    assert summary["best"]["percent"] == 100
    assert summary["last"]["percent"] == 100

    detail = QuizStore(root).detail(QuizStore(root).get(quiz_id))
    assert [item["percent"] for item in detail["attempts"]] == [100, 67]
    assert detail["best"]["score"] == 3
    assert len(detail["questions"]) == 3

    # Ids are opaque: traversal attempts never touch the filesystem.
    assert reloaded.get("../../etc/passwd") is None
    assert reloaded.delete("../anything") is False
    assert reloaded.delete(quiz_id) is True
    assert reloaded.get(quiz_id) is None
    assert reloaded.list_summaries() == []


def test_generation_repairs_bad_model_output_and_fails_clearly(monkeypatch) -> None:
    monkeypatch.setattr(generator_module, "get_llm_config", lambda: SimpleNamespace(max_tokens=2048))
    monkeypatch.setattr(generator_module, "get_response_language", lambda: "en")
    monkeypatch.setattr(
        generator_module, "task_llm_scope", lambda kind: contextlib.nullcontext()
    )

    bad = {
        "title": "Cells",
        "questions": [
            {
                "question_type": "choice",
                "question": "Which organelle makes ATP?",
                "options": ["Nucleus", "Mitochondrion"],
                "correct_answer": "E",
                "explanation": "Mitochondria produce ATP.",
            },
            {
                "question_type": "short_answer",
                "question": "What is the powerhouse of the cell?",
                "correct_answer": "mitochondrion",
                "explanation": "It produces ATP.",
                "difficulty": "hard",
            },
        ],
    }
    repaired = {
        "title": "Cells",
        "questions": [
            {
                "type": "multiple_choice",
                "question": "Which organelle makes ATP?",
                "options": {"A": "Nucleus", "B": "Mitochondrion", "C": "Ribosome", "D": "Golgi"},
                "answer": "B",
                "explanation": "Mitochondria produce ATP through respiration.",
                "difficulty": "easy",
            },
            {
                "type": "true_false",
                "question": "Mitochondria contain their own DNA.",
                "correct_answer": True,
                "explanation": "They carry mitochondrial DNA.",
                "difficulty": "medium",
            },
            {
                "type": "short_answer",
                "question": "Name the organelle that produces ATP.",
                "correct_answer": "mitochondrion",
                "explanation": "The mitochondrion is the site of ATP production.",
                "difficulty": "hard",
            },
        ],
    }
    calls: list[dict] = []

    async def fake_complete(**kwargs):
        calls.append(kwargs)
        return json.dumps(bad if len(calls) == 1 else repaired)

    monkeypatch.setattr(generator_module, "complete", fake_complete)
    result = asyncio.run(
        generate_quiz(
            QuizRequest(
                topic="Cell biology: energy and organelles",
                num_questions=3,
                difficulty="mixed",
                question_types=("choice", "concept", "short_answer"),
            )
        )
    )
    questions = result["questions"]
    assert len(calls) == 2
    assert "previous response" in calls[1]["prompt"]
    assert "no valid choice answer key" in calls[1]["prompt"]
    assert "already created" in calls[1]["prompt"]
    assert "question text" not in calls[1]["prompt"]
    assert [item["question_type"] for item in questions] == ["choice", "concept", "short_answer"]
    assert [item["question_id"] for item in questions] == ["q_1", "q_2", "q_3"]
    assert questions[0]["options"]["B"] == "Mitochondrion"
    assert questions[0]["correct_answer"] == "B"
    assert questions[1]["correct_answer"] == "true" and "options" not in questions[1]
    assert questions[2]["correct_answer"] == "mitochondrion"
    assert [item["difficulty"] for item in questions] == ["easy", "medium", "hard"]
    assert all(item["explanation"] for item in questions)
    assert result["title"] == "Cells" and result["notice"] == ""

    # The 1.5B model often writes options flat on the question and appends the
    # first question's answer after the array. That shape must still be usable.
    flat = {
        "title": "Cells",
        "questions": [
            {
                "type": "choice",
                "question": "Which organelle makes ATP?",
                "A": "Nucleus",
                "B": "Mitochondrion",
                "C": "Ribosome",
                "D": "Golgi",
            },
            {
                "type": "concept",
                "question": "Mitochondria contain their own DNA.",
                "correct_answer": "true",
                "explanation": "They carry mitochondrial DNA.",
            },
            {
                "type": "short_answer",
                "question": "Name the organelle that makes ATP.",
                "A": "Nucleus",
                "B": "Mitochondrion",
                "correct_answer": "B",
                "explanation": "This question is mislabeled and carries options.",
            },
        ],
        "A": "Nucleus",
        "B": "Mitochondrion",
        "C": "Ribosome",
        "D": "Golgi",
        "correct_answer": "B",
        "explanation": "Mitochondria produce ATP through respiration.",
    }
    _title, flat_questions, flat_problems = generator_module._evaluate(
        flat,
        ["choice", "concept", "short_answer"],
        ["choice", "concept", "short_answer"],
        "mixed",
    )
    assert [item["question_type"] for item in flat_questions] == [
        "choice",
        "concept",
        "short_answer",
    ]
    assert flat_questions[0]["correct_answer"] == "B"
    assert flat_questions[0]["options"]["B"] == "Mitochondrion"
    assert flat_questions[2]["correct_answer"] == "Mitochondrion"
    assert "options" not in flat_questions[2]
    assert any("converted" in problem for problem in flat_problems)

    # Nothing usable after the retry budget is a clear generation error, not an empty quiz.
    calls.clear()

    async def not_json(**kwargs):
        calls.append(kwargs)
        return "I cannot make a quiz."

    monkeypatch.setattr(generator_module, "complete", not_json)
    with pytest.raises(QuizGenerationError, match="could not produce a usable quiz"):
        asyncio.run(generate_quiz(QuizRequest(topic="Cells", num_questions=2)))
    assert len(calls) == generator_module.MAX_GENERATION_ATTEMPTS


def test_quiz_api_roundtrip_and_manifest_registration(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(
        "cuneifox.services.quiz_studio.store.quiz_studio_root",
        lambda: tmp_path / "quiz_studio",
    )
    generated = {"title": "Quick check", "questions": _questions(), "notice": ""}

    async def fake_generate(request: QuizRequest) -> dict:
        assert request.question_types == ("choice", "concept", "short_answer")
        return generated

    monkeypatch.setattr(quizzes, "generate_quiz", fake_generate)

    app = FastAPI()
    app.include_router(quizzes.router, prefix="/api/quizzes")
    with TestClient(app) as client:
        assert client.get("/api/quizzes").json() == {"items": [], "total": 0}
        assert client.post("/api/quizzes", json={"topic": "   "}).status_code == 422
        assert (
            client.post(
                "/api/quizzes",
                json={"topic": "Cells", "question_types": ["essay_unknown"]},
            ).status_code
            == 422
        )

        created = client.post(
            "/api/quizzes",
            json={
                "topic": "Cells",
                "source_notes": "Mitochondria produce ATP.",
                "num_questions": 3,
                "difficulty": "easy",
                "question_types": ["choice", "true_false", "short_answer"],
            },
        )
        assert created.status_code == 201, created.text
        created_body = created.json()
        quiz_id = created_body["id"]
        assert created_body["title"] == "Quick check"
        assert created_body["question_count"] == 3
        assert created_body["types"] == ["choice", "concept", "short_answer"]
        assert created_body["difficulty"] == "easy"
        assert len(created_body["questions"]) == 3

        listing = client.get("/api/quizzes").json()
        assert listing["total"] == 1 and listing["items"][0]["id"] == quiz_id
        assert "questions" not in listing["items"][0]

        attempt = client.post(
            f"/api/quizzes/{quiz_id}/attempts",
            json={
                "answers": [
                    {"question_id": "q_1", "answer": "B"},
                    {"question_id": "q_2", "answer": "false"},
                    {"question_id": "q_3", "answer": "Lyon"},
                ],
                "started_at": 1,
                "duration_seconds": 25,
            },
        )
        assert attempt.status_code == 200, attempt.text
        attempt_body = attempt.json()
        assert attempt_body["attempt"]["score"] == 1
        assert attempt_body["attempt"]["percent"] == 33
        assert attempt_body["attempt"]["duration_seconds"] == 25.0
        assert attempt_body["quiz"]["attempt_count"] == 1
        assert attempt_body["quiz"]["best"]["percent"] == 33

        detail = client.get(f"/api/quizzes/{quiz_id}")
        assert detail.status_code == 200
        assert detail.json()["attempt_count"] == 1
        assert len(detail.json()["attempts"]) == 1

        saved_second = client.post(
            f"/api/quizzes/{quiz_id}/attempts",
            json={
                "answers": [
                    {"question_id": "q_1", "answer": "B"},
                    {"question_id": "q_2", "answer": "true"},
                    {"question_id": "q_3", "answer": "paris"},
                ]
            },
        )
        assert saved_second.json()["quiz"]["best"]["percent"] == 100

        assert client.post("/api/quizzes/not-a-real-id/attempts", json={}).status_code == 404
        assert client.get("/api/quizzes/not-a-real-id").status_code == 404
        deleted = client.delete(f"/api/quizzes/{quiz_id}")
        assert deleted.status_code == 200 and deleted.json()["deleted"] is True
        assert client.get(f"/api/quizzes/{quiz_id}").status_code == 404
        assert client.delete(f"/api/quizzes/{quiz_id}").status_code == 404

    routes = catalog.manifests()["questions"]["routes"]
    quiz_route = next(
        route for route in routes if route["reference"] == "cuneifox.api.routers.quizzes:router"
    )
    assert quiz_route["auth"] == "learning"
    assert quiz_route["options"]["prefix"] == "/api/quizzes"
