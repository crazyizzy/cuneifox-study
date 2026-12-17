"""Quiz Studio API — AI quizzes and offline math drills with a persisted library."""

from __future__ import annotations

import asyncio
from datetime import datetime
import logging
from pathlib import Path
import re
from typing import Any

from fastapi import APIRouter, HTTPException, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from cuneifox.api.utils.http_headers import content_disposition
from cuneifox.services.llm.exceptions import LLMConfigError, LLMError
from cuneifox.services.math_practice import (
    DEFAULT_QUESTIONS as DEFAULT_MATH_QUESTIONS,
    MAX_QUESTIONS as MAX_MATH_QUESTIONS,
    MathPracticeError,
    generate_math_quiz,
    normalize_difficulty as normalize_math_difficulty,
    normalize_family as normalize_math_family,
)
from cuneifox.services.quiz_studio import (
    QUESTION_TYPES,
    QuizGenerationError,
    QuizNotFound,
    QuizRequest,
    QuizStore,
    ScoreReport,
    combined_report_paths,
    generate_quiz,
    normalize_question_type,
    normalize_quiz_difficulty,
    quiz_report_paths,
    report_needs_refresh,
    write_combined_score_report,
    write_quiz_score_report,
)

logger = logging.getLogger(__name__)

router = APIRouter()

MAX_TOPIC_CHARS = 2000
MAX_NOTES_CHARS = 20000
MAX_ANSWER_CHARS = 2000
API_BASE = "/api/quizzes"
PDF_MEDIA_TYPE = "application/pdf"
TEX_MEDIA_TYPE = "application/x-tex"


class CreateQuizRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    topic: str = Field(..., min_length=1, max_length=MAX_TOPIC_CHARS)
    source_notes: str = Field(default="", max_length=MAX_NOTES_CHARS)
    num_questions: int = Field(default=5, ge=1, le=15)
    difficulty: str = Field(default="medium", max_length=32)
    question_types: list[str] = Field(
        default_factory=lambda: ["choice", "concept"],
        min_length=1,
        max_length=len(QUESTION_TYPES),
    )

    @field_validator("topic")
    @classmethod
    def _topic_not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Enter a topic or prompt for the quiz.")
        return value

    @field_validator("difficulty")
    @classmethod
    def _normalize_difficulty(cls, value: str) -> str:
        return normalize_quiz_difficulty(value)

    @field_validator("question_types")
    @classmethod
    def _normalize_types(cls, value: list[str]) -> list[str]:
        resolved: list[str] = []
        for raw in value:
            question_type = normalize_question_type(raw)
            if not question_type:
                raise ValueError(f"Unsupported question type: {raw!r}")
            if question_type not in resolved:
                resolved.append(question_type)
        if not resolved:
            raise ValueError("Select at least one question type.")
        # Stable order keeps the stored quiz independent of the request order.
        return [question_type for question_type in QUESTION_TYPES if question_type in resolved]


class AttemptAnswerRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    question_id: str = Field(..., min_length=1, max_length=64)
    answer: str = Field(default="", max_length=MAX_ANSWER_CHARS)


class SaveAttemptRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    answers: list[AttemptAnswerRequest] = Field(default_factory=list, max_length=200)
    started_at: float | None = Field(default=None, ge=0)
    duration_seconds: float | None = Field(default=None, ge=0, le=86_400)


class LocalMathQuizRequest(BaseModel):
    """Settings for the deterministic, non-AI local math drill generator."""

    model_config = ConfigDict(extra="ignore")

    family: str = Field(default="mixed", max_length=64)
    # ``topic`` is accepted as a friendlier alias for the topic family.
    topic: str | None = Field(default=None, max_length=64)
    num_questions: int = Field(
        default=DEFAULT_MATH_QUESTIONS, ge=1, le=MAX_MATH_QUESTIONS
    )
    difficulty: str = Field(default="medium", max_length=32)
    seed: int | None = Field(default=None, ge=0, le=2**63 - 1)

    @model_validator(mode="before")
    @classmethod
    def _topic_as_family(cls, data: Any) -> Any:
        if (
            isinstance(data, dict)
            and "family" not in data
            and data.get("topic") is not None
        ):
            return {**data, "family": data["topic"]}
        return data

    @field_validator("family")
    @classmethod
    def _family(cls, value: str) -> str:
        return normalize_math_family(value)

    @field_validator("difficulty")
    @classmethod
    def _local_difficulty(cls, value: str) -> str:
        return normalize_math_difficulty(value)


def _safe_filename_part(value: str, fallback: str = "quiz") -> str:
    slug = re.sub(r"[^A-Za-z0-9._-]+", "-", str(value or "")).strip("-._")
    return slug[:60].strip("-._") or fallback


def _quiz_download_name(title: str, quiz_id: str, extension: str) -> str:
    return f"cuneifox-quiz-score-{_safe_filename_part(title)}-{quiz_id[:8]}.{extension}"


def _combined_download_name(extension: str) -> str:
    return f"cuneifox-quiz-scores-all-{datetime.now().strftime('%Y%m%d')}.{extension}"


def _download_response(path: Path, media_type: str, filename: str) -> FileResponse:
    return FileResponse(
        path=str(path),
        media_type=media_type,
        headers={
            "Content-Disposition": content_disposition(filename, disposition="attachment"),
            "Cache-Control": "private, no-store",
        },
    )


def _report_payload(result: ScoreReport, base_path: str) -> dict[str, Any]:
    payload = result.as_dict()
    payload["download_url"] = base_path
    payload["tex_download_url"] = f"{base_path}/tex"
    return payload


@router.get("")
async def list_quizzes() -> dict[str, Any]:
    """List the current workspace's saved quizzes, newest activity first."""
    store = QuizStore()
    items = await asyncio.to_thread(store.list_summaries)
    return {"items": items, "total": len(items)}


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_quiz(payload: CreateQuizRequest) -> dict[str, Any]:
    """Generate a quiz with the configured language model and save it."""
    request = QuizRequest(
        topic=payload.topic,
        source_notes=payload.source_notes,
        num_questions=payload.num_questions,
        difficulty=payload.difficulty,
        question_types=tuple(payload.question_types),
    )
    try:
        generated = await generate_quiz(request)
    except LLMConfigError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except LLMError as exc:
        logger.warning("Quiz Studio generation failed via language model: %s", exc)
        raise HTTPException(
            status_code=503,
            detail=(
                "Quiz generation needs a working language model. "
                "Check the model in Settings and try again."
            ),
        ) from exc
    except QuizGenerationError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    questions = generated.get("questions") or []
    if not questions:
        raise HTTPException(
            status_code=502,
            detail="The language model did not return any usable questions. Please try again.",
        )
    store = QuizStore()
    record = await asyncio.to_thread(
        store.create,
        title=generated.get("title") or payload.topic,
        topic=payload.topic,
        difficulty=payload.difficulty,
        types=payload.question_types,
        questions=questions,
        requested_count=payload.num_questions,
        notice=generated.get("notice") or "",
    )
    return store.detail(record)


@router.post("/local-math", status_code=status.HTTP_201_CREATED)
async def create_local_math_quiz(payload: LocalMathQuizRequest) -> dict[str, Any]:
    """Generate and save a deterministic math drill set without any model call.

    Accepts ``family`` (or ``topic``), ``num_questions`` (1-15),
    ``difficulty`` (easy|medium|hard|mixed) and an optional ``seed``. The
    resolved seed is stored in the quiz notice so the exact set can be
    recreated later.
    """
    try:
        generated = generate_math_quiz(
            family=payload.family,
            count=payload.num_questions,
            difficulty=payload.difficulty,
            seed=payload.seed,
        )
    except MathPracticeError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    store = QuizStore()
    record = await asyncio.to_thread(
        store.create,
        title=generated["title"],
        topic=generated["topic"],
        difficulty=payload.difficulty,
        types=generated["types"],
        questions=generated["questions"],
        requested_count=payload.num_questions,
        notice=generated["notice"],
    )
    return store.detail(record)


@router.get("/{quiz_id}")
async def get_quiz(quiz_id: str) -> dict[str, Any]:
    """Return one quiz with its questions and recent attempts."""
    store = QuizStore()
    record = await asyncio.to_thread(store.get, quiz_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Quiz not found")
    return store.detail(record)


@router.delete("/{quiz_id}")
async def delete_quiz(quiz_id: str) -> dict[str, Any]:
    """Delete a saved quiz and its attempt history."""
    store = QuizStore()
    deleted = await asyncio.to_thread(store.delete, quiz_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Quiz not found")
    return {"deleted": True, "id": quiz_id}


@router.post("/{quiz_id}/attempts")
async def save_attempt(quiz_id: str, payload: SaveAttemptRequest) -> dict[str, Any]:
    """Grade answers against the stored answer key and persist the attempt."""
    store = QuizStore()
    try:
        attempt, summary = await asyncio.to_thread(
            store.add_attempt,
            quiz_id,
            [answer.model_dump() for answer in payload.answers],
            started_at=payload.started_at,
            duration_seconds=payload.duration_seconds,
        )
    except QuizNotFound as exc:
        raise HTTPException(status_code=404, detail="Quiz not found") from exc
    return {"attempt": attempt, "quiz": summary}


@router.post("/reports/combined")
async def generate_combined_score_pdf() -> dict[str, Any]:
    """Build a combined LaTeX/PDF score report for every saved quiz."""
    store = QuizStore()
    result = await asyncio.to_thread(write_combined_score_report, store)
    return _report_payload(result, f"{API_BASE}/reports/combined")


@router.get(
    "/reports/combined",
    responses={
        200: {
            "description": "Combined score report PDF",
            "content": {"application/pdf": {"schema": {"type": "string", "format": "binary"}}},
        }
    },
)
async def download_combined_score_pdf(refresh: bool = False) -> FileResponse:
    """Download the combined score PDF, rebuilding it when missing or stale."""
    store = QuizStore()
    _tex_path, pdf_path = combined_report_paths(store)
    if refresh or report_needs_refresh(store, pdf_path):
        result = await asyncio.to_thread(write_combined_score_report, store)
        if result.pdf_path is None:
            raise HTTPException(
                status_code=503,
                detail=result.error or "The combined score PDF could not be generated.",
            )
    if not pdf_path.is_file():
        raise HTTPException(
            status_code=503,
            detail="The combined score PDF could not be generated.",
        )
    return _download_response(pdf_path, PDF_MEDIA_TYPE, _combined_download_name("pdf"))


@router.get(
    "/reports/combined/tex",
    responses={
        200: {
            "description": "Combined score report LaTeX source",
            "content": {"application/x-tex": {"schema": {"type": "string"}}},
        }
    },
)
async def download_combined_score_tex(refresh: bool = False) -> FileResponse:
    """Download the combined report's LaTeX source (generating it if needed)."""
    store = QuizStore()
    tex_path, _pdf_path = combined_report_paths(store)
    if refresh or report_needs_refresh(store, tex_path):
        await asyncio.to_thread(write_combined_score_report, store, build_pdf=False)
    if not tex_path.is_file():
        raise HTTPException(
            status_code=503,
            detail="The combined LaTeX report could not be generated.",
        )
    return _download_response(tex_path, TEX_MEDIA_TYPE, _combined_download_name("tex"))


@router.post("/{quiz_id}/score-pdf")
async def generate_quiz_score_pdf(quiz_id: str, include_details: bool = True) -> dict[str, Any]:
    """Render (and compile) one quiz's LaTeX/PDF score report."""
    store = QuizStore()
    try:
        result = await asyncio.to_thread(
            write_quiz_score_report,
            store,
            quiz_id,
            include_details=include_details,
        )
    except QuizNotFound as exc:
        raise HTTPException(status_code=404, detail="Quiz not found") from exc
    return _report_payload(result, f"{API_BASE}/{quiz_id}/score-pdf")


@router.get(
    "/{quiz_id}/score-pdf",
    responses={
        200: {
            "description": "Quiz score report PDF",
            "content": {"application/pdf": {"schema": {"type": "string", "format": "binary"}}},
        }
    },
)
async def download_quiz_score_pdf(
    quiz_id: str, include_details: bool = True, refresh: bool = False
) -> FileResponse:
    """Download one quiz's score PDF, rebuilding it when missing or stale."""
    store = QuizStore()
    record = await asyncio.to_thread(store.get, quiz_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Quiz not found")
    _tex_path, pdf_path = quiz_report_paths(store, quiz_id)
    if refresh or report_needs_refresh(store, pdf_path, quiz_id=quiz_id):
        result = await asyncio.to_thread(
            write_quiz_score_report,
            store,
            quiz_id,
            include_details=include_details,
        )
        if result.pdf_path is None:
            raise HTTPException(
                status_code=503,
                detail=result.error or "The score PDF could not be generated.",
            )
    if not pdf_path.is_file():
        raise HTTPException(
            status_code=503,
            detail="The score PDF could not be generated.",
        )
    title = str(record.get("title") or "quiz")
    return _download_response(pdf_path, PDF_MEDIA_TYPE, _quiz_download_name(title, quiz_id, "pdf"))


@router.get(
    "/{quiz_id}/score-pdf/tex",
    responses={
        200: {
            "description": "Quiz score report LaTeX source",
            "content": {"application/x-tex": {"schema": {"type": "string"}}},
        }
    },
)
async def download_quiz_score_tex(
    quiz_id: str, include_details: bool = True, refresh: bool = False
) -> FileResponse:
    """Download one quiz's LaTeX score report (generating it if needed)."""
    store = QuizStore()
    record = await asyncio.to_thread(store.get, quiz_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Quiz not found")
    tex_path, _pdf_path = quiz_report_paths(store, quiz_id)
    if refresh or report_needs_refresh(store, tex_path, quiz_id=quiz_id):
        await asyncio.to_thread(
            write_quiz_score_report,
            store,
            quiz_id,
            include_details=include_details,
            build_pdf=False,
        )
    if not tex_path.is_file():
        raise HTTPException(
            status_code=503,
            detail="The LaTeX score report could not be generated.",
        )
    title = str(record.get("title") or "quiz")
    return _download_response(tex_path, TEX_MEDIA_TYPE, _quiz_download_name(title, quiz_id, "tex"))
