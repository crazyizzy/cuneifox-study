"""LaTeX score reports for Quiz Studio, compiled to PDF with Tectonic.

Reports are built only from the saved quiz record (questions + attempts); no
language model is involved. Every report writes its LaTeX source under the
workspace's Quiz Studio export directory
(``<workspace>/chat/deep_question/quiz_studio/exports``). When Tectonic is
available the PDF is compiled in an isolated temporary directory and moved
next to the source, so a missing or failing Tectonic never loses the report:
the ``.tex`` file is still produced and the result carries a clear error.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import logging
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import tempfile
import time
from typing import Any
import uuid

from .grading import CHOICE, CONCEPT, normalize_question_type
from .store import QuizNotFound, QuizStore, summarize

logger = logging.getLogger(__name__)

EXPORT_DIRNAME = "exports"
TECTONIC_ENV_VAR = "CUNEIFOX_TECTONIC"
DEFAULT_TIMEOUT_SECONDS = 180.0
MAX_DETAIL_ATTEMPTS = 3
COMBINED_TITLE = "Combined score report"
_QUIZ_ID_RE = re.compile(r"^[a-f0-9]{32}$")

_TYPE_LABELS = {
    "choice": "Multiple choice",
    "concept": "True or false",
    "fill_in_blank": "Fill in the blank",
    "short_answer": "Short answer",
    "written": "Written",
    "coding": "Coding",
}
_DIFFICULTY_LABELS = {
    "easy": "Easy",
    "medium": "Medium",
    "hard": "Hard",
    "mixed": "Mixed",
}

_LATEX_ESCAPES = {
    "\\": r"\textbackslash{}",
    "&": r"\&",
    "%": r"\%",
    "$": r"\$",
    "#": r"\#",
    "_": r"\_",
    "{": r"\{",
    "}": r"\}",
    "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
}
_LATEX_SPECIAL_RE = re.compile(r"[\\&%$#_{}~^]")

_PREAMBLE = r"""\documentclass[11pt]{article}
\usepackage[a4paper,margin=2cm]{geometry}
\usepackage{booktabs}
\usepackage{longtable}
\usepackage{array}
\usepackage[hidelinks]{hyperref}
\hypersetup{pdftitle={Quiz Studio score report},pdfauthor={Quiz Studio}}
\setlength{\parindent}{0pt}
\setlength{\parskip}{0.55em}
\renewcommand{\arraystretch}{1.2}
\newcolumntype{L}[1]{>{\raggedright\arraybackslash}p{#1}}
"""


class ScorePdfError(RuntimeError):
    """A score report could not be built for a reason other than a bad quiz id."""


@dataclass(frozen=True)
class ScoreReport:
    """Outcome of writing one report; ``pdf_path`` is ``None`` when compilation failed."""

    kind: str
    quiz_id: str | None
    title: str
    quiz_count: int
    attempts: int
    tex_path: Path
    pdf_path: Path | None
    error: str = ""
    include_details: bool = True
    generated_at: float = 0.0

    @property
    def pdf_available(self) -> bool:
        return self.pdf_path is not None

    @property
    def ok(self) -> bool:
        return self.pdf_path is not None

    def as_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "quiz_id": self.quiz_id,
            "title": self.title,
            "quiz_count": self.quiz_count,
            "attempts": self.attempts,
            "include_details": self.include_details,
            "ok": self.ok,
            "pdf_available": self.pdf_available,
            "error": self.error,
            "tex_path": str(self.tex_path),
            "pdf_path": str(self.pdf_path) if self.pdf_path is not None else None,
            "generated_at": self.generated_at,
        }


# ---------------------------------------------------------------------------
# Pure text helpers
# ---------------------------------------------------------------------------


def escape_latex(value: Any) -> str:
    """Escape user text so it is typeset literally by LaTeX.

    A single regex pass maps every special character (including backslash)
    exactly once, so replacements such as ``\\textbackslash{}`` are never
    re-escaped. Control characters other than newline/tab are dropped.
    """
    text = "" if value is None else str(value)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = "".join(char for char in text if char in "\n\t" or ord(char) >= 32)
    return _LATEX_SPECIAL_RE.sub(lambda match: _LATEX_ESCAPES[match.group(0)], text)


def _inline(value: Any) -> str:
    """Collapse whitespace so a value fits one line of text or a table cell."""
    return re.sub(r"\s+", " ", "" if value is None else str(value)).strip()


def _as_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def format_timestamp(timestamp: Any) -> str:
    value = _as_float(timestamp)
    if value <= 0:
        return "-"
    try:
        return datetime.fromtimestamp(value).strftime("%Y-%m-%d %H:%M")
    except (OverflowError, OSError, ValueError):
        return "-"


def format_date(timestamp: Any) -> str:
    value = _as_float(timestamp)
    if value <= 0:
        return "-"
    try:
        return datetime.fromtimestamp(value).strftime("%Y-%m-%d")
    except (OverflowError, OSError, ValueError):
        return "-"


def format_duration(seconds: Any) -> str:
    total = int(round(max(0.0, _as_float(seconds))))
    if total < 60:
        return f"{total}s"
    minutes, secs = divmod(total, 60)
    if minutes < 60:
        return f"{minutes}m {secs:02d}s"
    hours, minutes = divmod(minutes, 60)
    return f"{hours}h {minutes:02d}m"


def _difficulty_label(value: Any) -> str:
    key = _inline(value).lower()
    return _DIFFICULTY_LABELS.get(key, _inline(value) or "Not specified")


def _type_label(question: dict[str, Any]) -> str:
    question_type = normalize_question_type(question.get("question_type"))
    return _TYPE_LABELS.get(question_type, "Question")


def _record_attempts(record: dict[str, Any]) -> list[dict[str, Any]]:
    return [item for item in (record.get("attempts") or []) if isinstance(item, dict)]


def _record_questions(record: dict[str, Any]) -> list[dict[str, Any]]:
    return [item for item in (record.get("questions") or []) if isinstance(item, dict)]


def _attempts_chronological(attempts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    # Stored newest-first; reverse first so equal timestamps keep the order the
    # attempts were taken in (oldest first).
    return sorted(reversed(attempts), key=lambda item: _as_float(item.get("completed_at")))


def _options(question: dict[str, Any]) -> dict[str, Any]:
    options = question.get("options")
    return options if isinstance(options, dict) else {}


def _format_choice(value: Any, options: dict[str, Any]) -> str:
    raw = _inline(value)
    if not raw:
        return ""
    key = raw.rstrip(".").strip().upper()
    # Only a bare option key ("B", "(B)", "B.") gets the option text appended.
    if key.startswith("(") and key.endswith(")"):
        key = key[1:-1].strip()
    if key in options:
        return f"{key}. {_inline(options[key])}"
    return raw


def _format_true_false(value: Any) -> str:
    raw = _inline(value)
    lowered = raw.lower()
    if lowered in {"true", "t", "yes", "y", "1"}:
        return "True"
    if lowered in {"false", "f", "no", "n", "0"}:
        return "False"
    return raw


def format_user_answer(question: dict[str, Any], answer: Any) -> str:
    """Plain-text rendering of a submitted answer, matching the runner's labels."""
    raw = _inline(answer)
    if not raw:
        return "No answer"
    question_type = normalize_question_type(question.get("question_type"))
    if question_type == CHOICE:
        return _format_choice(raw, _options(question)) or raw
    if question_type == CONCEPT:
        return _format_true_false(raw) or raw
    return raw


def format_correct_answer(question: dict[str, Any], correct_answer: Any) -> str:
    """Plain-text rendering of the answer key for one question."""
    question_type = normalize_question_type(question.get("question_type"))
    fallback = _inline(question.get("correct_answer"))
    value = _inline(correct_answer) or fallback
    if question_type == CHOICE:
        return _format_choice(value, _options(question)) or "(not set)"
    if question_type == CONCEPT:
        return _format_true_false(value) or "(not set)"
    return value or "(not set)"


# ---------------------------------------------------------------------------
# LaTeX documents
# ---------------------------------------------------------------------------


def _score_summary_line(score: dict[str, Any] | None) -> str:
    if not isinstance(score, dict):
        return "No attempts yet"
    got = int(_as_float(score.get("score")))
    total = int(_as_float(score.get("total")))
    percent = int(_as_float(score.get("percent")))
    return f"{got}/{total} ({percent}%)"


def _document_header(
    title: str, subtitle: str, generated_at: float, *, report_label: str
) -> list[str]:
    return [
        _PREAMBLE,
        r"\begin{document}",
        r"\begin{center}",
        r"{\LARGE\bfseries " + escape_latex(title) + r"}\\[0.35em]",
        r"{\large " + escape_latex(subtitle) + r"}\\[0.25em]",
        r"{\small "
        + escape_latex(report_label)
        + " "
        + escape_latex(format_timestamp(generated_at))
        + "}",
        r"\end{center}",
    ]


def _overview_table(rows: list[tuple[str, str]]) -> list[str]:
    lines = [
        r"\begin{tabular}{@{}L{3.0cm}L{13.2cm}@{}}",
        r"\toprule",
        r"\textbf{Field} & \textbf{Value} \\",
        r"\midrule",
    ]
    for label, value in rows:
        lines.append(f"{escape_latex(label)} & {escape_latex(value)} \\\\")
    lines.extend([r"\bottomrule", r"\end{tabular}"])
    return lines


def _attempt_table(attempts: list[dict[str, Any]]) -> list[str]:
    lines = [
        r"\begin{longtable}{@{}c L{5.4cm} c c L{2.4cm}@{}}",
        r"\toprule",
        r"\textbf{Attempt} & \textbf{Completed} & \textbf{Score} & \textbf{Percent} & \textbf{Duration} \\",
        r"\midrule",
        r"\endhead",
        r"\bottomrule",
        r"\endfoot",
    ]
    for number, attempt in enumerate(attempts, start=1):
        score = int(_as_float(attempt.get("score")))
        total = int(_as_float(attempt.get("total")))
        percent = int(_as_float(attempt.get("percent")))
        lines.append(
            f"{number} & {escape_latex(format_timestamp(attempt.get('completed_at')))} & "
            f"{score}/{total} & {percent}\\% & "
            f"{escape_latex(format_duration(attempt.get('duration_seconds')))} \\\\"
        )
    lines.append(r"\end{longtable}")
    return lines


def _answer_details(
    questions: list[dict[str, Any]],
    attempts: list[dict[str, Any]],
) -> list[str]:
    """Question-by-question review for the most recent attempts."""
    if not questions:
        return ["No question-level details are available for this quiz."]
    selected = attempts[-MAX_DETAIL_ATTEMPTS:]
    lines: list[str] = []
    for offset, attempt in enumerate(selected):
        number = len(attempts) - len(selected) + offset + 1
        score = int(_as_float(attempt.get("score")))
        total = int(_as_float(attempt.get("total")))
        percent = int(_as_float(attempt.get("percent")))
        completed = format_timestamp(attempt.get("completed_at"))
        lines.append(
            r"\subsection*{Attempt "
            + str(number)
            + r" --- "
            + f"{score}/{total} ({percent}\\%) --- "
            + escape_latex(completed)
            + "}"
        )
        by_question: dict[str, dict[str, Any]] = {}
        for entry in attempt.get("answers") or []:
            if isinstance(entry, dict) and entry.get("question_id"):
                by_question[str(entry["question_id"])] = entry
        lines.append(r"\begin{enumerate}")
        for question in questions:
            question_id = str(question.get("question_id") or "")
            entry = by_question.get(question_id) or {}
            correct = bool(entry.get("is_correct"))
            verdict = "Correct" if correct else "Incorrect"
            question_text = _inline(question.get("question")) or "(Question text unavailable)"
            lines.extend(
                [
                    r"\item \textbf{"
                    + escape_latex(_type_label(question))
                    + r"} --- \textbf{"
                    + verdict
                    + "}",
                    "",
                    escape_latex(question_text),
                    "",
                    r"\textit{Your answer:} "
                    + escape_latex(format_user_answer(question, entry.get("answer", ""))),
                    "",
                    r"\textit{Correct answer:} "
                    + escape_latex(
                        format_correct_answer(question, entry.get("correct_answer", ""))
                    ),
                ]
            )
            explanation = _inline(question.get("explanation"))
            if explanation:
                lines.extend(["", r"\textit{Explanation:} " + escape_latex(explanation)])
            lines.append("")
        lines.append(r"\end{enumerate}")
    return lines


def build_quiz_report_latex(
    record: dict[str, Any],
    *,
    include_details: bool = True,
    generated_at: float | None = None,
) -> str:
    """Build the LaTeX source for one quiz's score report."""
    generated = time.time() if generated_at is None else float(generated_at)
    summary = summarize(record)
    attempts = _attempts_chronological(_record_attempts(record))
    questions = _record_questions(record)
    title = _inline(record.get("title")) or "Quiz"

    lines = _document_header(
        title,
        "Cuneifox Quiz Studio --- Score Report",
        generated,
        report_label="Generated",
    )
    lines.append(r"\section*{Quiz overview}")
    lines.extend(
        _overview_table(
            [
                ("Topic", _inline(record.get("topic")) or "Not specified"),
                ("Difficulty", _difficulty_label(record.get("difficulty"))),
                ("Created", format_timestamp(record.get("created_at"))),
                ("Questions", str(len(questions))),
                ("Attempts", str(len(attempts))),
                ("Best score", _score_summary_line(summary.get("best"))),
                ("Last score", _score_summary_line(summary.get("last"))),
            ]
        )
    )

    lines.append(r"\section*{Attempts}")
    if attempts:
        lines.extend(_attempt_table(attempts))
    else:
        lines.append(
            "No attempts have been recorded for this quiz yet. "
            "Complete the quiz to generate scores here."
        )

    if include_details and attempts:
        lines.append(r"\section*{Answer details}")
        if len(attempts) > MAX_DETAIL_ATTEMPTS:
            lines.append(
                f"Question-level review for the most recent {MAX_DETAIL_ATTEMPTS} of "
                f"{len(attempts)} attempts. The score table above covers every attempt."
            )
        lines.extend(_answer_details(questions, attempts))

    lines.append(r"\end{document}")
    return "\n".join(lines) + "\n"


def _load_records(store: QuizStore) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for summary in store.list_summaries():
        record = store.get(str(summary.get("id") or ""))
        if record is not None:
            records.append(record)
    return records


def build_combined_report_latex(
    records: list[dict[str, Any]],
    *,
    generated_at: float | None = None,
) -> str:
    """Build the LaTeX source for a combined report across all saved quizzes."""
    generated = time.time() if generated_at is None else float(generated_at)
    prepared: list[tuple[dict[str, Any], dict[str, Any], list[dict[str, Any]]]] = []
    all_attempts: list[tuple[float, str, dict[str, Any]]] = []
    for record in records:
        if not isinstance(record, dict):
            continue
        summary = summarize(record)
        attempts = _attempts_chronological(_record_attempts(record))
        prepared.append((record, summary, attempts))
        title = _inline(record.get("title")) or "Quiz"
        for attempt in attempts:
            all_attempts.append((_as_float(attempt.get("completed_at")), title, attempt))

    total_attempts = len(all_attempts)
    attempted_quizzes = sum(1 for _record, _summary, attempts in prepared if attempts)
    percents = [
        int(_as_float(attempt.get("percent"))) for _completed, _title, attempt in all_attempts
    ]
    average_line = f"{round(sum(percents) / len(percents))}%" if percents else "No attempts yet"

    lines = _document_header(
        "Quiz Studio --- Combined Score Report",
        "Cuneifox Quiz Studio",
        generated,
        report_label="Generated",
    )
    lines.append(r"\section*{Overview}")
    lines.extend(
        _overview_table(
            [
                ("Quizzes", f"{len(prepared)} ({attempted_quizzes} with attempts)"),
                ("Total attempts", str(total_attempts)),
                ("Average score", average_line),
            ]
        )
    )

    if not prepared:
        lines.append("No saved quizzes were found. Create a quiz in Quiz Studio and try again.")
    else:
        lines.append(r"\section*{Quiz summary}")
        lines.extend(
            [
                r"\begin{longtable}{@{}L{5.0cm} c c c c L{2.6cm}@{}}",
                r"\toprule",
                r"\textbf{Quiz} & \textbf{Questions} & \textbf{Attempts} & \textbf{Best} & \textbf{Last} & \textbf{Last attempt} \\",
                r"\midrule",
                r"\endhead",
                r"\bottomrule",
                r"\endfoot",
            ]
        )
        for record, summary, attempts in prepared:
            best = summary.get("best") if isinstance(summary.get("best"), dict) else None
            last = summary.get("last") if isinstance(summary.get("last"), dict) else None
            last_attempt = attempts[-1] if attempts else {}
            best_percent = f"{int(_as_float(best.get('percent')))}\\%" if best else "-"
            last_percent = f"{int(_as_float(last.get('percent')))}\\%" if last else "-"
            lines.append(
                f"{escape_latex(_inline(record.get('title')) or 'Quiz')} & "
                f"{len(_record_questions(record))} & "
                f"{len(attempts)} & "
                f"{best_percent} & "
                f"{last_percent} & "
                f"{escape_latex(format_date(last_attempt.get('completed_at')))} \\\\"
            )
        lines.append(r"\end{longtable}")

        lines.append(r"\section*{All attempts}")
        if not all_attempts:
            lines.append("No attempts have been recorded for any quiz yet.")
        else:
            lines.extend(
                [
                    r"\begin{longtable}{@{}L{5.2cm} L{3.5cm} c c L{1.8cm}@{}}",
                    r"\toprule",
                    r"\textbf{Quiz} & \textbf{Completed} & \textbf{Score} & \textbf{Percent} & \textbf{Duration} \\",
                    r"\midrule",
                    r"\endhead",
                    r"\bottomrule",
                    r"\endfoot",
                ]
            )
            for completed_at, title, attempt in sorted(
                all_attempts, key=lambda item: item[0], reverse=True
            ):
                score = int(_as_float(attempt.get("score")))
                total = int(_as_float(attempt.get("total")))
                percent = int(_as_float(attempt.get("percent")))
                lines.append(
                    f"{escape_latex(title)} & {escape_latex(format_timestamp(completed_at))} & "
                    f"{score}/{total} & {percent}\\% & "
                    f"{escape_latex(format_duration(attempt.get('duration_seconds')))} \\\\"
                )
            lines.append(r"\end{longtable}")

    lines.append(r"\end{document}")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Export paths, staleness and Tectonic compilation
# ---------------------------------------------------------------------------


def _validate_quiz_id(quiz_id: str) -> str:
    value = str(quiz_id or "")
    if not _QUIZ_ID_RE.match(value):
        raise QuizNotFound(value)
    return value


def _export_root(store: QuizStore, export_dir: Path | str | None = None) -> Path:
    if export_dir is not None:
        return Path(export_dir)
    return store.root / EXPORT_DIRNAME


def quiz_report_paths(
    store: QuizStore, quiz_id: str, export_dir: Path | str | None = None
) -> tuple[Path, Path]:
    """Where one quiz's ``.tex`` and ``.pdf`` reports live in the workspace."""
    safe_id = _validate_quiz_id(quiz_id)
    base = _export_root(store, export_dir)
    return base / f"quiz-{safe_id}-score.tex", base / f"quiz-{safe_id}-score.pdf"


def combined_report_paths(
    store: QuizStore, export_dir: Path | str | None = None
) -> tuple[Path, Path]:
    base = _export_root(store, export_dir)
    return base / "all-quizzes-score.tex", base / "all-quizzes-score.pdf"


def report_needs_refresh(
    store: QuizStore,
    artifact: Path,
    *,
    quiz_id: str | None = None,
) -> bool:
    """True when an export is missing or older than the quiz data it renders."""
    try:
        artifact_mtime = artifact.stat().st_mtime
    except OSError:
        return True
    if quiz_id is not None:
        candidates = [store.quizzes_dir / f"{_validate_quiz_id(quiz_id)}.json"]
    else:
        candidates = (
            [path for path in store.quizzes_dir.glob("*.json") if not path.name.startswith(".")]
            if store.quizzes_dir.is_dir()
            else []
        )
    for path in candidates:
        try:
            if path.stat().st_mtime > artifact_mtime:
                return True
        except OSError:
            continue
    return False


def resolve_tectonic() -> str | None:
    """The Tectonic executable to run, honouring the ``CUNEIFOX_TECTONIC`` override."""
    override = os.environ.get(TECTONIC_ENV_VAR, "").strip()
    if override:
        return override
    return shutil.which("tectonic")


def _write_text_atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    try:
        temp.write_text(text, encoding="utf-8")
        os.replace(temp, path)
    finally:
        try:
            temp.unlink(missing_ok=True)
        except OSError:
            pass


def _error_tail(output: str, limit: int = 700) -> str:
    lines = [re.sub(r"\s+", " ", line).strip() for line in (output or "").splitlines()]
    compact = " | ".join(line for line in lines if line)
    return compact[-limit:]


def _terminate(process: subprocess.Popen[str]) -> None:
    """Stop Tectonic (and its process group) after a timeout, then reap it."""
    if process.poll() is not None:
        return
    try:
        if os.name == "posix":
            os.killpg(os.getpgid(process.pid), signal.SIGKILL)
        else:
            process.kill()
    except (ProcessLookupError, PermissionError, OSError):
        try:
            process.kill()
        except OSError:
            pass
    try:
        process.communicate(timeout=5)
    except (subprocess.TimeoutExpired, ValueError, OSError):
        pass


def _run_tectonic(tex_source: str, *, timeout: float, workdir: Path) -> tuple[Path | None, str]:
    """Compile LaTeX inside ``workdir``; returns ``(pdf_path, error)``."""
    binary = resolve_tectonic()
    if not binary:
        return None, (
            "Tectonic is not installed or not on PATH, so the PDF could not be built. "
            "The LaTeX source (.tex) was saved; install Tectonic and retry, or set "
            f"{TECTONIC_ENV_VAR} to the Tectonic executable."
        )
    tex_path = workdir / "report.tex"
    tex_path.write_text(tex_source, encoding="utf-8")
    outdir = workdir / "out"
    outdir.mkdir(parents=True, exist_ok=True)
    command = [
        binary,
        "--untrusted",
        "--outdir",
        str(outdir),
        str(tex_path),
    ]
    try:
        process = subprocess.Popen(
            command,
            cwd=str(workdir),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            start_new_session=(os.name == "posix"),
        )
    except FileNotFoundError:
        return None, (
            f"Tectonic executable not found at {binary!r}, so the PDF could not be built. "
            "The LaTeX source (.tex) was saved."
        )
    except OSError as exc:
        return None, f"Could not start Tectonic ({exc}). The LaTeX source (.tex) was saved."
    try:
        stdout, stderr = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        _terminate(process)
        return None, (
            f"Tectonic timed out after {int(timeout)} seconds while building the PDF. "
            "The LaTeX source (.tex) was saved."
        )
    if process.returncode != 0:
        detail = _error_tail(stderr or stdout)
        suffix = f" Details: {detail}" if detail else ""
        return None, (
            f"Tectonic could not compile the report (exit {process.returncode}). "
            f"The LaTeX source (.tex) was saved.{suffix}"
        )
    pdf_path = outdir / "report.pdf"
    if not pdf_path.is_file():
        return None, (
            "Tectonic finished without producing a PDF. The LaTeX source (.tex) was saved."
        )
    return pdf_path, ""


def compile_report_pdf(
    tex_source: str,
    pdf_path: Path,
    *,
    timeout: float | None = None,
) -> tuple[bool, str]:
    """Compile ``tex_source`` and atomically place the PDF at ``pdf_path``.

    Tectonic runs in a private temporary directory; its output is copied only
    after a successful compile, so a failed or timed-out build never leaves a
    partial PDF behind.
    """
    limit = float(DEFAULT_TIMEOUT_SECONDS if timeout is None else timeout)
    with tempfile.TemporaryDirectory(prefix="cuneifox-quiz-pdf-") as temp_dir:
        built, error = _run_tectonic(tex_source, timeout=limit, workdir=Path(temp_dir))
        if built is None:
            return False, error
        try:
            pdf_path.parent.mkdir(parents=True, exist_ok=True)
            staged = pdf_path.with_name(f".{pdf_path.name}.{uuid.uuid4().hex}.tmp")
            try:
                shutil.copyfile(built, staged)
                os.replace(staged, pdf_path)
            finally:
                try:
                    staged.unlink(missing_ok=True)
                except OSError:
                    pass
        except OSError as exc:
            return False, f"The PDF was built but could not be saved to {pdf_path}: {exc}"
    return True, ""


def _save_report(
    source: str,
    tex_path: Path,
    pdf_path: Path,
    *,
    build_pdf: bool,
    timeout: float | None,
) -> tuple[Path | None, str]:
    _write_text_atomic(tex_path, source)
    if not build_pdf:
        return None, ""
    ok, error = compile_report_pdf(source, pdf_path, timeout=timeout)
    if ok:
        return pdf_path, ""
    # A previous build must not be mistaken for this (failed) one.
    try:
        pdf_path.unlink(missing_ok=True)
    except OSError:
        pass
    return None, error


def write_quiz_score_report(
    store: QuizStore,
    quiz_id: str,
    *,
    include_details: bool = True,
    build_pdf: bool = True,
    timeout: float | None = None,
    generated_at: float | None = None,
    export_dir: Path | str | None = None,
) -> ScoreReport:
    """Render (and optionally compile) one quiz's score report into the workspace."""
    record = store.get(quiz_id)
    if record is None:
        raise QuizNotFound(quiz_id)
    tex_path, pdf_path = quiz_report_paths(store, quiz_id, export_dir)
    generated = time.time() if generated_at is None else float(generated_at)
    source = build_quiz_report_latex(
        record,
        include_details=include_details,
        generated_at=generated,
    )
    built, error = _save_report(
        source,
        tex_path,
        pdf_path,
        build_pdf=build_pdf,
        timeout=timeout,
    )
    return ScoreReport(
        kind="quiz",
        quiz_id=str(quiz_id),
        title=_inline(record.get("title")) or "Quiz",
        quiz_count=1,
        attempts=len(_record_attempts(record)),
        tex_path=tex_path,
        pdf_path=built,
        error=error,
        include_details=bool(include_details),
        generated_at=generated,
    )


def write_combined_score_report(
    store: QuizStore,
    *,
    build_pdf: bool = True,
    timeout: float | None = None,
    generated_at: float | None = None,
    export_dir: Path | str | None = None,
) -> ScoreReport:
    """Render (and optionally compile) the combined report across all saved quizzes."""
    records = _load_records(store)
    tex_path, pdf_path = combined_report_paths(store, export_dir)
    generated = time.time() if generated_at is None else float(generated_at)
    source = build_combined_report_latex(records, generated_at=generated)
    built, error = _save_report(
        source,
        tex_path,
        pdf_path,
        build_pdf=build_pdf,
        timeout=timeout,
    )
    return ScoreReport(
        kind="combined",
        quiz_id=None,
        title=COMBINED_TITLE,
        quiz_count=len(records),
        attempts=sum(len(_record_attempts(record)) for record in records),
        tex_path=tex_path,
        pdf_path=built,
        error=error,
        include_details=False,
        generated_at=generated,
    )


__all__ = [
    "COMBINED_TITLE",
    "DEFAULT_TIMEOUT_SECONDS",
    "EXPORT_DIRNAME",
    "MAX_DETAIL_ATTEMPTS",
    "ScorePdfError",
    "ScoreReport",
    "TECTONIC_ENV_VAR",
    "build_combined_report_latex",
    "build_quiz_report_latex",
    "combined_report_paths",
    "compile_report_pdf",
    "escape_latex",
    "format_correct_answer",
    "format_date",
    "format_duration",
    "format_timestamp",
    "format_user_answer",
    "quiz_report_paths",
    "report_needs_refresh",
    "resolve_tectonic",
    "write_combined_score_report",
    "write_quiz_score_report",
]
