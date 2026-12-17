"""Pure normalization and grading used by quiz generation and saved attempts.

Questions use the same canonical shape the rest of the app already renders
(see ``web/lib/quiz-types.ts``): ``choice`` questions carry an ``A``/``B``/...
option map and a key answer, ``concept`` questions are true/false statements
answered with ``"true"`` / ``"false"``, and the remaining types carry a
reference answer.
"""

from __future__ import annotations

import re
import time
import unicodedata
import uuid
from typing import Any

from cuneifox.services.math_practice import check_math_answer

CHOICE = "choice"
CONCEPT = "concept"
FILL_IN_BLANK = "fill_in_blank"
SHORT_ANSWER = "short_answer"
WRITTEN = "written"
CODING = "coding"
QUESTION_TYPES: tuple[str, ...] = (
    CHOICE,
    CONCEPT,
    FILL_IN_BLANK,
    SHORT_ANSWER,
    WRITTEN,
    CODING,
)
DIFFICULTIES: tuple[str, ...] = ("easy", "medium", "hard")
MAX_OPTIONS = 6

_TYPE_ALIASES = {
    "choice": CHOICE,
    "multiple_choice": CHOICE,
    "multiplechoice": CHOICE,
    "multiple_choice_question": CHOICE,
    "single_choice": CHOICE,
    "mcq": CHOICE,
    "radio": CHOICE,
    "选项": CHOICE,
    "选择题": CHOICE,
    "单选题": CHOICE,
    "concept": CONCEPT,
    "true_false": CONCEPT,
    "truefalse": CONCEPT,
    "true_or_false": CONCEPT,
    "tf": CONCEPT,
    "boolean": CONCEPT,
    "judgement": CONCEPT,
    "judgment": CONCEPT,
    "判断题": CONCEPT,
    "short_answer": SHORT_ANSWER,
    "shortanswer": SHORT_ANSWER,
    "short": SHORT_ANSWER,
    "open_ended": SHORT_ANSWER,
    "open_response": SHORT_ANSWER,
    "fill_in_blank": FILL_IN_BLANK,
    "fill_in_the_blank": FILL_IN_BLANK,
    "fill_blank": FILL_IN_BLANK,
    "fill_the_blank": FILL_IN_BLANK,
    "cloze": FILL_IN_BLANK,
    "blank": FILL_IN_BLANK,
    "written": WRITTEN,
    "essay": WRITTEN,
    "long_answer": WRITTEN,
    "longanswer": WRITTEN,
    "coding": CODING,
    "code": CODING,
    "programming": CODING,
    "code_writing": CODING,
    "algorithm": CODING,
    "编程题": CODING,
    "代码题": CODING,
    "论述题": WRITTEN,
    "作文题": WRITTEN,
    "简答题": SHORT_ANSWER,
    "填空题": FILL_IN_BLANK,
}

_TRUE_VALUES = {"true", "t", "yes", "y", "1", "正确", "对", "是", "成立"}
_FALSE_VALUES = {"false", "f", "no", "n", "0", "错误", "错", "否", "不成立"}

_DIFFICULTY_ALIASES = {
    "easy": "easy",
    "simple": "easy",
    "beginner": "easy",
    "basic": "easy",
    "简单": "easy",
    "易": "easy",
    "medium": "medium",
    "moderate": "medium",
    "intermediate": "medium",
    "normal": "medium",
    "中等": "medium",
    "中": "medium",
    "hard": "hard",
    "difficult": "hard",
    "advanced": "hard",
    "complex": "hard",
    "challenging": "hard",
    "困难": "hard",
    "难": "hard",
}

_MIXED_VALUES = {"", "auto", "any", "mixed", "mix", "varied", "adaptive"}

# "A. text", "A) text", "(A) text" — the punctuation is what makes this safe to
# strip from an option label ("A planet …" is left alone).
_OPTION_LABEL_PREFIX = re.compile(r"^[\(\[]?\s*([A-Fa-f])\s*[\)\].:：\-–—]\s*")
_ANSWER_LETTER = re.compile(r"^[\(\[]?\s*([A-Fa-f])\s*[\)\].:：\-–—]?\s*")
_ANSWER_LETTER_WORD = re.compile(r"\b([A-F])\b")
_TRIM_PUNCTUATION = " \t\r\n.,;:!?。，；：！？、\"'“”‘’()（）[]【】{}"


def clean_text(value: Any, limit: int, *, multiline: bool = False) -> str:
    """Coerce a model/request value to a bounded string."""
    if value is None:
        return ""
    text = str(value).strip()
    if not multiline:
        text = re.sub(r"\s+", " ", text)
    return text[:limit].strip()


def normalize_question_type(value: Any) -> str:
    """Map a model/API type label onto choice|concept|short_answer ("" if unknown)."""
    key = re.sub(r"[\s\-]+", "_", str(value or "").strip().lower())
    return _TYPE_ALIASES.get(key, "")


def normalize_quiz_difficulty(value: Any) -> str:
    """Normalize the quiz-level setting; unknown values fall back to medium."""
    key = re.sub(r"[\s\-]+", "_", str(value or "").strip().lower())
    if key in _MIXED_VALUES:
        return "mixed"
    return _DIFFICULTY_ALIASES.get(key, "medium")


def normalize_difficulty(value: Any, fallback: str = "medium") -> str:
    """Normalize a per-question difficulty (never "mixed")."""
    key = re.sub(r"[\s\-]+", "_", str(value or "").strip().lower())
    resolved = _DIFFICULTY_ALIASES.get(key)
    if resolved:
        return resolved
    return fallback if fallback in DIFFICULTIES else "medium"


def normalize_true_false(value: Any) -> str:
    """Return the canonical ``"true"`` / ``"false"`` answer, or ``""``."""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if value == 1:
            return "true"
        if value == 0:
            return "false"
        return ""
    text = unicodedata.normalize("NFKC", str(value or "")).strip().lower()
    text = text.strip(_TRIM_PUNCTUATION)
    if text in _TRUE_VALUES:
        return "true"
    if text in _FALSE_VALUES:
        return "false"
    return ""


def normalize_short_text(value: Any) -> str:
    """Comparison form for short answers: NFKC, casefold, spacing, punctuation."""
    text = unicodedata.normalize("NFKC", str(value or ""))
    text = re.sub(r"\s+", " ", text.casefold()).strip()
    return text.strip(_TRIM_PUNCTUATION)


def normalize_options(raw: Any) -> dict[str, str] | None:
    """Accept a dict or list of options and return a validated A/B/... map."""
    if isinstance(raw, dict):
        entries = list(raw.items())
    elif isinstance(raw, list):
        entries = [(chr(ord("A") + index), value) for index, value in enumerate(raw)]
    else:
        return None
    options: dict[str, str] = {}
    for _key, value in entries:
        if isinstance(value, dict):
            value = value.get("text") or value.get("label") or value.get("content") or ""
        text = clean_text(value, 400)
        prefixed = _OPTION_LABEL_PREFIX.sub("", text, count=1).strip()
        if prefixed:
            text = prefixed
        if not text:
            continue
        letter = chr(ord("A") + len(options))
        options[letter] = text
        if len(options) == MAX_OPTIONS:
            break
    if len(options) < 2:
        return None
    folded = [value.casefold() for value in options.values()]
    if len(set(folded)) != len(folded):
        return None
    return options


def resolve_choice_answer(raw: Any, options: dict[str, str] | None) -> str:
    """Resolve a model/user answer to an option key, or ``""`` when unclear."""
    if not isinstance(options, dict) or not options:
        return ""
    keys = list(options.keys())
    if isinstance(raw, bool):
        return ""
    if isinstance(raw, int):
        return keys[raw] if 0 <= raw < len(keys) else ""
    text = clean_text(raw, 300)
    if not text:
        return ""
    folded_text = text.casefold()

    # Exact key, optionally wrapped ("(A)", "A.", "Option A").
    stripped = text.strip("()[]{} .:：-–—").upper()
    if stripped in options:
        return stripped
    match = _ANSWER_LETTER.match(text)
    if match:
        candidate = match.group(1).upper()
        if candidate in options:
            remainder = text[match.end():].strip()
            if not remainder or remainder.casefold() in {
                option.casefold() for option in options.values()
            }:
                return candidate
    prefixed = re.sub(r"^(?:option|choice|answer)\s*[:：]?\s*", "", text, flags=re.IGNORECASE)
    match = _ANSWER_LETTER.match(prefixed)
    if match:
        candidate = match.group(1).upper()
        if candidate in options:
            return candidate

    # Full option text ("4" when option B is "4").
    for key, label in options.items():
        if folded_text == label.strip().casefold():
            return key
    # Single-letter mentions inside prose ("the answer is B").
    letters = {letter for letter in _ANSWER_LETTER_WORD.findall(text.upper()) if letter in options}
    if len(letters) == 1:
        return letters.pop()
    # 1-based option numbers ("2" = B); 0 is read as the first option.
    if text.isdigit():
        number = int(text)
        if number == 0 and keys:
            return keys[0]
        if 1 <= number <= len(keys):
            return keys[number - 1]
    return ""


def grade_answer(question: dict[str, Any], raw_answer: Any) -> tuple[bool, str, str]:
    """Grade one answer.

    Returns ``(is_correct, canonical_correct_answer, normalized_user_answer)``.
    """
    question_type = normalize_question_type(question.get("question_type")) or SHORT_ANSWER
    answer = clean_text(raw_answer, 2000, multiline=True)

    if question_type == CHOICE:
        options = question.get("options") if isinstance(question.get("options"), dict) else {}
        correct_key = resolve_choice_answer(question.get("correct_answer"), options)
        user_key = resolve_choice_answer(answer, options) if answer else ""
        return bool(user_key) and user_key == correct_key, correct_key, user_key

    if question_type == CONCEPT:
        correct_tf = normalize_true_false(question.get("correct_answer"))
        user_tf = normalize_true_false(answer) if answer else ""
        return bool(user_tf) and user_tf == correct_tf, correct_tf, user_tf

    correct_text = clean_text(question.get("correct_answer"), 300)
    if str(question.get("answer_check") or "").strip().lower() == "math":
        # Local math drills accept equivalent forms ("3/4", "0.75", "x = 3")
        # instead of only the exact reference string.
        return check_math_answer(correct_text, answer), correct_text, answer
    correct_norm = normalize_short_text(correct_text)
    user_norm = normalize_short_text(answer)
    return bool(user_norm) and user_norm == correct_norm, correct_text, answer


def grade_attempt(
    questions: list[dict[str, Any]],
    answers: list[dict[str, Any]] | dict[str, Any] | None,
    *,
    started_at: float | None = None,
    duration_seconds: float | None = None,
    now: float | None = None,
) -> dict[str, Any]:
    """Grade every quiz question and build the persisted attempt record."""
    completed_at = float(now if now is not None else time.time())
    submitted: dict[str, str] = {}
    if isinstance(answers, dict):
        for key, value in answers.items():
            submitted[str(key)] = clean_text(value, 2000, multiline=True)
    elif isinstance(answers, list):
        for item in answers:
            if not isinstance(item, dict):
                continue
            question_id = str(item.get("question_id") or "").strip()
            if question_id:
                submitted[question_id] = clean_text(item.get("answer"), 2000, multiline=True)

    if duration_seconds is not None:
        duration = float(duration_seconds)
    elif started_at is not None and float(started_at) > 0 and float(started_at) <= completed_at:
        duration = completed_at - float(started_at)
    else:
        duration = 0.0
    duration = round(min(max(duration, 0.0), 24 * 3600), 3)

    results: list[dict[str, Any]] = []
    score = 0
    for question in questions or []:
        if not isinstance(question, dict):
            continue
        question_id = str(question.get("question_id") or "")
        raw_answer = submitted.get(question_id, "")
        is_correct, correct_answer, _normalized = grade_answer(question, raw_answer)
        if is_correct:
            score += 1
        results.append(
            {
                "question_id": question_id,
                "answer": raw_answer,
                "is_correct": is_correct,
                "correct_answer": correct_answer,
            }
        )
    total = len(results)
    percent = round(100 * score / total) if total else 0
    return {
        "id": uuid.uuid4().hex,
        "started_at": round(completed_at - duration, 3),
        "completed_at": round(completed_at, 3),
        "duration_seconds": duration,
        "score": score,
        "total": total,
        "percent": percent,
        "answers": results,
    }


__all__ = [
    "CHOICE",
    "CONCEPT",
    "DIFFICULTIES",
    "QUESTION_TYPES",
    "SHORT_ANSWER",
    "clean_text",
    "grade_answer",
    "grade_attempt",
    "normalize_difficulty",
    "normalize_options",
    "normalize_question_type",
    "normalize_quiz_difficulty",
    "normalize_short_text",
    "normalize_true_false",
    "resolve_choice_answer",
]
