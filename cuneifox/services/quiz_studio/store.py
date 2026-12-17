"""File-backed Quiz Studio library.

One JSON document per quiz lives under the caller's workspace question
directory (``<workspace>/chat/deep_question/quiz_studio/quizzes/<id>.json``).
Resolving the root per operation — not at import time — keeps it scoped to the
current account and content workspace, and means the library survives backend
restarts and workspace switches. Attempt history is embedded in the quiz
document so a quiz and its scores can never drift apart.
"""

from __future__ import annotations

import json
import logging
import os
import re
import threading
import time
import uuid
from pathlib import Path
from typing import Any

from cuneifox.services.path_service import get_path_service

from .grading import (
    CHOICE,
    clean_text,
    grade_attempt,
    normalize_question_type,
    normalize_quiz_difficulty,
)

logger = logging.getLogger(__name__)

STORAGE_DIRNAME = "quiz_studio"
MAX_ATTEMPT_HISTORY = 50
RECENT_ATTEMPT_LIMIT = 20
_QUIZ_ID = re.compile(r"^[a-f0-9]{32}$")
_LOCK = threading.RLock()


class QuizNotFound(LookupError):
    """No readable quiz exists under this id in the current workspace."""


def quiz_studio_root() -> Path:
    """The workspace-local Quiz Studio directory for the current request scope."""
    return get_path_service().get_question_dir() / STORAGE_DIRNAME


def _score_summary(attempt: dict[str, Any] | None) -> dict[str, Any] | None:
    if not isinstance(attempt, dict):
        return None
    return {
        "score": int(attempt.get("score") or 0),
        "total": int(attempt.get("total") or 0),
        "percent": int(attempt.get("percent") or 0),
        "completed_at": float(attempt.get("completed_at") or 0.0),
    }


def summarize(record: dict[str, Any]) -> dict[str, Any]:
    """The lightweight shape the library grid renders."""
    questions = record.get("questions") if isinstance(record.get("questions"), list) else []
    attempts = [item for item in (record.get("attempts") or []) if isinstance(item, dict)]
    best = (
        max(
            attempts,
            key=lambda item: (
                int(item.get("percent") or 0),
                int(item.get("score") or 0),
                float(item.get("completed_at") or 0.0),
            ),
        )
        if attempts
        else None
    )
    return {
        "id": str(record.get("id") or ""),
        "title": str(record.get("title") or ""),
        "topic": str(record.get("topic") or ""),
        "question_count": len(questions),
        "requested_count": int(record.get("requested_count") or len(questions)),
        "difficulty": str(record.get("difficulty") or ""),
        "types": [str(value) for value in (record.get("types") or [])],
        "created_at": float(record.get("created_at") or 0.0),
        "updated_at": float(record.get("updated_at") or 0.0),
        "attempt_count": len(attempts),
        "best": _score_summary(best),
        "last": _score_summary(attempts[0] if attempts else None),
    }


def _resolved_types(types: Any, questions: list[dict[str, Any]]) -> list[str]:
    resolved: list[str] = []
    for value in types or []:
        question_type = normalize_question_type(value)
        if question_type and question_type not in resolved:
            resolved.append(question_type)
    if not resolved:
        for question in questions:
            question_type = normalize_question_type(question.get("question_type"))
            if question_type and question_type not in resolved:
                resolved.append(question_type)
    return resolved


class QuizStore:
    """CRUD + attempt history for one workspace's quiz library."""

    def __init__(self, root: Path | str | None = None) -> None:
        self._root = Path(root) if root is not None else None

    @property
    def root(self) -> Path:
        return self._root if self._root is not None else quiz_studio_root()

    @property
    def quizzes_dir(self) -> Path:
        return self.root / "quizzes"

    def _quiz_path(self, quiz_id: str) -> Path:
        if not _QUIZ_ID.match(str(quiz_id or "")):
            raise QuizNotFound(str(quiz_id))
        return self.quizzes_dir / f"{quiz_id}.json"

    def _read(self, path: Path) -> dict[str, Any] | None:
        try:
            raw = path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return None
        except OSError as exc:
            logger.warning("Could not read quiz file %s: %s", path.name, exc)
            return None
        try:
            record = json.loads(raw)
        except ValueError:
            logger.warning("Ignoring unreadable quiz file %s (invalid JSON).", path.name)
            return None
        if not isinstance(record, dict) or not record.get("id"):
            return None
        return record

    def _write(self, record: dict[str, Any]) -> None:
        directory = self.quizzes_dir
        directory.mkdir(parents=True, exist_ok=True)
        target = self._quiz_path(str(record["id"]))
        temp = directory / f".{record['id']}.{uuid.uuid4().hex}.tmp"
        try:
            temp.write_text(
                json.dumps(record, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            os.replace(temp, target)
        finally:
            try:
                temp.unlink(missing_ok=True)
            except OSError:
                pass

    def list_summaries(self) -> list[dict[str, Any]]:
        directory = self.quizzes_dir
        if not directory.is_dir():
            return []
        summaries: list[dict[str, Any]] = []
        for path in sorted(directory.glob("*.json")):
            if path.name.startswith("."):
                continue
            record = self._read(path)
            if record is not None:
                summaries.append(summarize(record))
        summaries.sort(key=lambda item: (-item["updated_at"], -item["created_at"], item["id"]))
        return summaries

    def get(self, quiz_id: str) -> dict[str, Any] | None:
        try:
            path = self._quiz_path(quiz_id)
        except QuizNotFound:
            return None
        with _LOCK:
            return self._read(path)

    def create(
        self,
        *,
        title: str,
        topic: str,
        difficulty: str,
        types: list[str] | tuple[str, ...],
        questions: list[dict[str, Any]],
        requested_count: int | None = None,
        notice: str = "",
    ) -> dict[str, Any]:
        now = time.time()
        stored_questions = [dict(question) for question in questions if isinstance(question, dict)]
        record: dict[str, Any] = {
            "id": uuid.uuid4().hex,
            "title": clean_text(title, 120) or "Quiz",
            "topic": clean_text(topic, 2000, multiline=True),
            "difficulty": normalize_quiz_difficulty(difficulty),
            "types": _resolved_types(types, stored_questions) or [CHOICE],
            "requested_count": int(requested_count or len(stored_questions)),
            "questions": stored_questions,
            "notice": clean_text(notice, 300),
            "created_at": round(now, 3),
            "updated_at": round(now, 3),
            "attempts": [],
        }
        with _LOCK:
            self._write(record)
        return record

    def delete(self, quiz_id: str) -> bool:
        try:
            path = self._quiz_path(quiz_id)
        except QuizNotFound:
            return False
        with _LOCK:
            try:
                path.unlink()
            except FileNotFoundError:
                return False
            except OSError as exc:
                logger.warning("Could not delete quiz %s: %s", quiz_id, exc)
                return False
        return True

    def add_attempt(
        self,
        quiz_id: str,
        answers: list[dict[str, Any]] | dict[str, Any] | None,
        *,
        started_at: float | None = None,
        duration_seconds: float | None = None,
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        """Grade and persist one attempt; returns ``(attempt, summary)``."""
        with _LOCK:
            try:
                path = self._quiz_path(quiz_id)
            except QuizNotFound as exc:
                raise QuizNotFound(quiz_id) from exc
            record = self._read(path)
            if record is None:
                raise QuizNotFound(quiz_id)
            attempt = grade_attempt(
                record.get("questions") or [],
                answers,
                started_at=started_at,
                duration_seconds=duration_seconds,
            )
            attempt["quiz_id"] = quiz_id
            history = [item for item in (record.get("attempts") or []) if isinstance(item, dict)]
            history.insert(0, attempt)
            record["attempts"] = history[:MAX_ATTEMPT_HISTORY]
            record["updated_at"] = float(attempt["completed_at"])
            self._write(record)
            return attempt, summarize(record)

    def detail(self, record: dict[str, Any]) -> dict[str, Any]:
        """Summary plus questions and recent attempts for the runner."""
        summary = summarize(record)
        attempts = [
            item for item in (record.get("attempts") or []) if isinstance(item, dict)
        ][:RECENT_ATTEMPT_LIMIT]
        return {
            **summary,
            "questions": list(record.get("questions") or []),
            "attempts": attempts,
            "notice": str(record.get("notice") or ""),
        }


__all__ = [
    "MAX_ATTEMPT_HISTORY",
    "RECENT_ATTEMPT_LIMIT",
    "QuizNotFound",
    "QuizStore",
    "STORAGE_DIRNAME",
    "quiz_studio_root",
    "summarize",
]
