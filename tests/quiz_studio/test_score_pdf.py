"""Targeted coverage for Quiz Studio's LaTeX/PDF score reports."""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

import pytest

pytest.importorskip("fastapi")

from fastapi import FastAPI
from fastapi.testclient import TestClient

from cuneifox.api.routers import quizzes
from cuneifox.services.quiz_studio import (
    EXPORT_DIRNAME,
    QuizNotFound,
    QuizStore,
    build_combined_report_latex,
    build_quiz_report_latex,
    combined_report_paths,
    escape_latex,
    quiz_report_paths,
    report_needs_refresh,
    score_pdf,
    write_combined_score_report,
    write_quiz_score_report,
)

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "generate_quiz_score_pdfs.py"
GENERATED_AT = 1_700_000_000.0


def _questions() -> list[dict]:
    return [
        {
            "question_id": "q_1",
            "question_type": "choice",
            "question": "What is 2 + 2? (100% sure & $x_1$)",
            "options": {"A": "3", "B": "4", "C": "5"},
            "correct_answer": "B",
            "explanation": "Two plus two is four.",
            "difficulty": "easy",
        },
        {
            "question_id": "q_2",
            "question_type": "concept",
            "question": "Water boils at 100 C at sea level.",
            "correct_answer": "true",
            "explanation": "At standard pressure.",
            "difficulty": "easy",
        },
        {
            "question_id": "q_3",
            "question_type": "short_answer",
            "question": "What is the capital of France?",
            "correct_answer": "Paris",
            "explanation": "Paris is the capital.",
            "difficulty": "easy",
        },
    ]


def _fake_compile(tex_source: str, pdf_path: Path, *, timeout=None):
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    pdf_path.write_bytes(b"%PDF-1.4\n% fake compile\n")
    return True, ""


def test_escape_latex_escapes_every_special_character() -> None:
    raw = r"50% & $x_1$ #2 {a} ~ ^ \ end"
    assert escape_latex(raw) == (
        r"50\% \& \$x\_1\$ \#2 \{a\} \textasciitilde{} \textasciicircum{} "
        r"\textbackslash{} end"
    )
    # User text can never close the document or start a command.
    assert escape_latex(r"\end{document}") == r"\textbackslash{}end\{document\}"
    # Control characters are dropped; newlines/tabs stay for callers to collapse.
    assert escape_latex("a\x00b\x07c\nd\te") == "abc\nd\te"
    assert escape_latex(None) == ""


def test_build_quiz_report_escapes_text_and_lists_attempts(tmp_path: Path) -> None:
    store = QuizStore(tmp_path / "quiz_studio")
    record = store.create(
        title="Basics & 100% _weird_ {title}",
        topic="General knowledge: 2 + 2 = 4 & more",
        difficulty="easy",
        types=["choice", "concept", "short_answer"],
        questions=_questions(),
        requested_count=3,
    )
    quiz_id = record["id"]
    store.add_attempt(
        quiz_id,
        [
            {"question_id": "q_1", "answer": "B"},
            {"question_id": "q_2", "answer": "False"},
            {"question_id": "q_3", "answer": "Paris"},
        ],
        duration_seconds=42,
    )
    store.add_attempt(
        quiz_id,
        [
            {"question_id": "q_1", "answer": "B"},
            {"question_id": "q_2", "answer": "true"},
            {"question_id": "q_3", "answer": "Paris"},
        ],
        duration_seconds=75,
    )
    record = store.get(quiz_id)
    assert record is not None

    latex = build_quiz_report_latex(record, include_details=True, generated_at=GENERATED_AT)
    assert r"Basics \& 100\% \_weird\_ \{title\}" in latex
    assert r"General knowledge: 2 + 2 = 4 \& more" in latex
    assert "Cuneifox Quiz Studio --- Score Report" in latex
    assert r"Best score & 3/3 (100\%)" in latex
    assert r"Last score & 3/3 (100\%)" in latex
    # Both attempts, oldest first, with score/percent/duration.
    assert r"2/3 & 67\% & 42s \\" in latex
    assert r"3/3 & 100\% & 1m 15s \\" in latex
    assert latex.index(r"2/3 & 67\% & 42s \\") < latex.index(r"3/3 & 100\% & 1m 15s \\")
    # Question-level details escape user text and show both answers.
    assert "Answer details" in latex
    assert r"\subsection*{Attempt 1 --- 2/3 (67\%) --- " in latex
    assert r"What is 2 + 2? (100\% sure \& \$x\_1\$)" in latex
    assert r"\textit{Your answer:} B. 4" in latex
    assert r"\textit{Your answer:} False" in latex
    assert r"\textit{Correct answer:} True" in latex
    assert r"\textit{Explanation:} Two plus two is four." in latex

    summary_only = build_quiz_report_latex(record, include_details=False, generated_at=GENERATED_AT)
    assert "Answer details" not in summary_only
    assert r"\textit{Your answer:}" not in summary_only
    assert r"2/3 & 67\% & 42s \\" in summary_only


def test_build_quiz_report_handles_quiz_without_attempts(tmp_path: Path) -> None:
    store = QuizStore(tmp_path / "quiz_studio")
    record = store.create(
        title="Empty quiz",
        topic="Nothing attempted",
        difficulty="medium",
        types=["choice"],
        questions=_questions()[:1],
        requested_count=1,
    )
    record = store.get(record["id"])
    assert record is not None
    latex = build_quiz_report_latex(record, generated_at=GENERATED_AT)
    assert "No attempts have been recorded for this quiz yet." in latex
    assert r"Best score & No attempts yet" in latex
    assert "Answer details" not in latex
    assert r"\begin{longtable}" not in latex


def test_write_quiz_report_tex_only_and_export_paths(tmp_path: Path) -> None:
    store = QuizStore(tmp_path / "quiz_studio")
    record = store.create(
        title="Export paths",
        topic="Paths",
        difficulty="easy",
        types=["choice"],
        questions=_questions()[:1],
        requested_count=1,
    )
    quiz_id = record["id"]
    store.add_attempt(quiz_id, [{"question_id": "q_1", "answer": "B"}], duration_seconds=9)

    out = tmp_path / "custom-exports"
    report = write_quiz_score_report(
        store,
        quiz_id,
        include_details=False,
        build_pdf=False,
        export_dir=out,
        generated_at=GENERATED_AT,
    )
    tex_path, pdf_path = quiz_report_paths(store, quiz_id, export_dir=out)
    assert report.tex_path == tex_path
    assert report.pdf_path is None and not pdf_path.exists()
    assert report.kind == "quiz" and report.attempts == 1
    assert report.ok is False and report.error == ""
    assert tex_path.read_text(encoding="utf-8") == build_quiz_report_latex(
        store.get(quiz_id), include_details=False, generated_at=GENERATED_AT
    )
    assert "-score.tex" in tex_path.name and tex_path.parent == out

    default_tex, _ = quiz_report_paths(store, quiz_id)
    assert default_tex.parent == store.root / EXPORT_DIRNAME

    with pytest.raises(QuizNotFound):
        write_quiz_score_report(store, "../not-a-quiz", build_pdf=False)
    with pytest.raises(QuizNotFound):
        write_quiz_score_report(store, "0" * 32, build_pdf=False)


def test_report_needs_refresh_tracks_quiz_data(tmp_path: Path) -> None:
    store = QuizStore(tmp_path / "quiz_studio")
    record = store.create(
        title="Freshness",
        topic="Freshness",
        difficulty="easy",
        types=["choice"],
        questions=_questions()[:1],
        requested_count=1,
    )
    quiz_id = record["id"]
    tex_path, _ = quiz_report_paths(store, quiz_id)
    assert report_needs_refresh(store, tex_path, quiz_id=quiz_id) is True

    write_quiz_score_report(store, quiz_id, build_pdf=False)
    assert report_needs_refresh(store, tex_path, quiz_id=quiz_id) is False

    quiz_path = store.quizzes_dir / f"{quiz_id}.json"
    future = time.time() + 30
    os.utime(quiz_path, (future, future))
    assert report_needs_refresh(store, tex_path, quiz_id=quiz_id) is True

    past = time.time() - 30
    os.utime(quiz_path, (past, past))
    combined_tex, _ = combined_report_paths(store)
    write_combined_score_report(store, build_pdf=False)
    assert report_needs_refresh(store, combined_tex) is False
    os.utime(quiz_path, (future, future))
    assert report_needs_refresh(store, combined_tex) is True


def test_combined_report_lists_quizzes_and_attempts(tmp_path: Path) -> None:
    store = QuizStore(tmp_path / "quiz_studio")
    algebra = store.create(
        title="Algebra & 100%",
        topic="Algebra",
        difficulty="easy",
        types=["choice"],
        questions=_questions()[:2],
        requested_count=2,
    )
    geometry = store.create(
        title="Geometry",
        topic="Geometry",
        difficulty="medium",
        types=["choice"],
        questions=_questions()[:1],
        requested_count=1,
    )
    store.add_attempt(
        algebra["id"],
        [{"question_id": "q_1", "answer": "B"}, {"question_id": "q_2", "answer": "False"}],
        duration_seconds=65,
    )

    records = [store.get(algebra["id"]), store.get(geometry["id"])]
    latex = build_combined_report_latex(records, generated_at=GENERATED_AT)
    assert "Quiz Studio --- Combined Score Report" in latex
    assert r"Algebra \& 100\%" in latex and "Geometry" in latex
    assert "Quizzes & 2 (1 with attempts)" in latex
    assert "Total attempts & 1" in latex
    assert r"Average score & 50\%" in latex
    assert r"1/2 & 50\% & 1m 05s \\" in latex
    assert "Quiz summary" in latex and "All attempts" in latex

    no_attempts = build_combined_report_latex([store.get(geometry["id"])])
    assert "No attempts have been recorded for any quiz yet." in no_attempts
    assert "Quizzes & 1 (0 with attempts)" in no_attempts

    empty = build_combined_report_latex([])
    assert "No saved quizzes were found" in empty

    out = tmp_path / "combined-out"
    report = write_combined_score_report(store, build_pdf=False, export_dir=out)
    assert report.kind == "combined" and report.quiz_count == 2 and report.attempts == 1
    assert Path(report.tex_path).is_file() and report.pdf_path is None
    assert Path(report.tex_path).parent == out


def test_compile_failure_keeps_tex_and_clears_stale_pdf(tmp_path: Path, monkeypatch) -> None:
    store = QuizStore(tmp_path / "quiz_studio")
    record = store.create(
        title="Fallback",
        topic="Fallback",
        difficulty="easy",
        types=["choice"],
        questions=_questions()[:1],
        requested_count=1,
    )
    quiz_id = record["id"]
    store.add_attempt(quiz_id, [{"question_id": "q_1", "answer": "B"}], duration_seconds=5)
    tex_path, pdf_path = quiz_report_paths(store, quiz_id)
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    pdf_path.write_bytes(b"%PDF-stale")

    monkeypatch.setattr(score_pdf, "resolve_tectonic", lambda: None)
    report = write_quiz_score_report(store, quiz_id)

    assert report.ok is False and report.pdf_path is None
    assert "Tectonic" in report.error and ".tex" in report.error
    assert tex_path.is_file()
    # A stale PDF from an earlier build must not survive a failed rebuild.
    assert not pdf_path.exists()


@pytest.mark.skipif(os.name != "posix", reason="POSIX process-group timeout test")
def test_compile_timeout_kills_tectonic_and_returns_error(tmp_path: Path, monkeypatch) -> None:
    fake = tmp_path / "slow-tectonic"
    fake.write_text("#!/bin/sh\nsleep 30\n", encoding="utf-8")
    fake.chmod(0o755)
    monkeypatch.setenv(score_pdf.TECTONIC_ENV_VAR, str(fake))

    pdf_path = tmp_path / "out" / "report.pdf"
    started = time.monotonic()
    ok, error = score_pdf.compile_report_pdf(
        "\\documentclass{article}\\begin{document}x\\end{document}",
        pdf_path,
        timeout=0.5,
    )
    elapsed = time.monotonic() - started

    assert ok is False
    assert "timed out" in error and ".tex" in error
    assert elapsed < 10
    assert not pdf_path.exists()


@pytest.mark.skipif(shutil.which("tectonic") is None, reason="Tectonic is not installed")
def test_tectonic_smoke_builds_real_pdf(tmp_path: Path) -> None:
    store = QuizStore(tmp_path / "quiz_studio")
    record = store.create(
        title="Smoke & 100%",
        topic="Real LaTeX compile",
        difficulty="easy",
        types=["choice", "concept", "short_answer"],
        questions=_questions(),
        requested_count=3,
    )
    quiz_id = record["id"]
    store.add_attempt(
        quiz_id,
        [
            {"question_id": "q_1", "answer": "B"},
            {"question_id": "q_2", "answer": "False"},
            {"question_id": "q_3", "answer": "Paris"},
        ],
        duration_seconds=42,
    )

    report = write_quiz_score_report(store, quiz_id, include_details=True)

    assert report.ok, report.error
    assert report.pdf_path is not None and report.pdf_path.is_file()
    assert report.pdf_path.read_bytes().startswith(b"%PDF")
    assert report.pdf_path.stat().st_size > 1000
    assert report.tex_path.is_file()
    assert report.attempts == 1


def test_score_pdf_api_generates_downloads_and_falls_back(tmp_path: Path, monkeypatch) -> None:
    root = tmp_path / "quiz_studio"
    store = QuizStore(root)
    record = store.create(
        title="API quiz",
        topic="API",
        difficulty="easy",
        types=["choice", "concept", "short_answer"],
        questions=_questions(),
        requested_count=3,
    )
    quiz_id = record["id"]
    store.add_attempt(
        quiz_id,
        [
            {"question_id": "q_1", "answer": "B"},
            {"question_id": "q_2", "answer": "False"},
            {"question_id": "q_3", "answer": "Paris"},
        ],
        duration_seconds=30,
    )
    blank = store.create(
        title="Blank quiz",
        topic="No attempts yet",
        difficulty="medium",
        types=["choice"],
        questions=_questions()[:1],
        requested_count=1,
    )

    compiled: list[Path] = []

    def tracking_compile(tex_source: str, pdf_path: Path, *, timeout=None):
        compiled.append(pdf_path)
        return _fake_compile(tex_source, pdf_path, timeout=timeout)

    monkeypatch.setattr(score_pdf, "compile_report_pdf", tracking_compile)
    monkeypatch.setattr("cuneifox.services.quiz_studio.store.quiz_studio_root", lambda: root)

    app = FastAPI()
    app.include_router(quizzes.router, prefix="/api/quizzes")
    with TestClient(app) as client:
        generated = client.post(f"/api/quizzes/{quiz_id}/score-pdf?include_details=false")
        assert generated.status_code == 200, generated.text
        body = generated.json()
        assert body["ok"] is True and body["pdf_available"] is True
        assert body["kind"] == "quiz" and body["quiz_id"] == quiz_id
        assert body["attempts"] == 1 and body["include_details"] is False
        assert body["download_url"] == f"/api/quizzes/{quiz_id}/score-pdf"
        assert body["tex_download_url"] == f"/api/quizzes/{quiz_id}/score-pdf/tex"
        assert Path(body["pdf_path"]).is_file()
        assert "Answer details" not in Path(body["tex_path"]).read_text(encoding="utf-8")
        assert compiled and compiled[-1] == Path(body["pdf_path"])
        assert len(compiled) == 1

        # A quiz without attempts still gets a report, noting the empty history.
        blank_report = client.post(f"/api/quizzes/{blank['id']}/score-pdf")
        assert blank_report.status_code == 200, blank_report.text
        blank_body = blank_report.json()
        assert blank_body["ok"] is True and blank_body["attempts"] == 0
        assert "No attempts have been recorded" in Path(blank_body["tex_path"]).read_text(
            encoding="utf-8"
        )
        assert len(compiled) == 2

        pdf = client.get(f"/api/quizzes/{quiz_id}/score-pdf")
        assert pdf.status_code == 200
        assert pdf.headers["content-type"].startswith("application/pdf")
        assert pdf.content.startswith(b"%PDF")
        disposition = pdf.headers["content-disposition"]
        assert "attachment" in disposition
        assert "cuneifox-quiz-score" in disposition and ".pdf" in disposition
        assert len(compiled) == 2  # a fresh export is reused as-is

        # A new attempt makes the cached export stale: the next download rebuilds.
        time.sleep(0.02)
        store.add_attempt(
            quiz_id,
            [
                {"question_id": "q_1", "answer": "B"},
                {"question_id": "q_2", "answer": "true"},
                {"question_id": "q_3", "answer": "Paris"},
            ],
            duration_seconds=12,
        )
        refreshed = client.get(f"/api/quizzes/{quiz_id}/score-pdf")
        assert refreshed.status_code == 200 and refreshed.content.startswith(b"%PDF")
        assert len(compiled) == 3
        assert "Answer details" in Path(body["tex_path"]).read_text(encoding="utf-8")

        tex = client.get(f"/api/quizzes/{quiz_id}/score-pdf/tex")
        assert tex.status_code == 200
        assert tex.headers["content-type"].startswith("application/x-tex")
        assert "cuneifox-quiz-score" in tex.headers["content-disposition"]
        assert ".tex" in tex.headers["content-disposition"]
        assert "API quiz" in tex.text

        combined = client.post("/api/quizzes/reports/combined")
        assert combined.status_code == 200, combined.text
        combined_body = combined.json()
        assert combined_body["ok"] is True and combined_body["kind"] == "combined"
        assert combined_body["quiz_count"] == 2 and combined_body["attempts"] == 2
        assert combined_body["download_url"] == "/api/quizzes/reports/combined"
        assert combined_body["tex_download_url"] == "/api/quizzes/reports/combined/tex"
        combined_pdf = client.get("/api/quizzes/reports/combined")
        assert combined_pdf.status_code == 200
        assert combined_pdf.content.startswith(b"%PDF")
        assert "cuneifox-quiz-scores-all" in combined_pdf.headers["content-disposition"]
        combined_tex = client.get("/api/quizzes/reports/combined/tex")
        assert combined_tex.status_code == 200
        assert "All attempts" in combined_tex.text

        missing = "0" * 32
        assert client.post(f"/api/quizzes/{missing}/score-pdf").status_code == 404
        assert client.get(f"/api/quizzes/{missing}/score-pdf").status_code == 404
        assert client.get(f"/api/quizzes/{missing}/score-pdf/tex").status_code == 404
        assert client.get("/api/quizzes/not-a-quiz/score-pdf/tex").status_code == 404

        # Tectonic failure: POST still returns the .tex result with a clear error,
        # and a direct PDF download reports 503 while the .tex download works.
        monkeypatch.setattr(
            score_pdf,
            "compile_report_pdf",
            lambda tex_source, pdf_path, *, timeout=None: (
                False,
                "Tectonic is not installed or not on PATH. The LaTeX source (.tex) was saved.",
            ),
        )
        failed = client.post(f"/api/quizzes/{quiz_id}/score-pdf")
        assert failed.status_code == 200
        failed_body = failed.json()
        assert failed_body["ok"] is False and failed_body["pdf_available"] is False
        assert "Tectonic" in failed_body["error"]
        assert Path(failed_body["tex_path"]).is_file()
        fallback_pdf = client.get(f"/api/quizzes/{quiz_id}/score-pdf")
        assert fallback_pdf.status_code == 503
        assert "Tectonic" in fallback_pdf.json()["detail"]
        fallback_tex = client.get(f"/api/quizzes/{quiz_id}/score-pdf/tex")
        assert fallback_tex.status_code == 200
        assert "API quiz" in fallback_tex.text


def test_script_generates_tex_and_handles_edge_cases(tmp_path: Path) -> None:
    root = tmp_path / "quiz_studio"
    store = QuizStore(root)
    record = store.create(
        title="Script quiz",
        topic="Script",
        difficulty="easy",
        types=["choice"],
        questions=_questions()[:1],
        requested_count=1,
    )
    store.add_attempt(record["id"], [{"question_id": "q_1", "answer": "B"}], duration_seconds=7)
    out = tmp_path / "out"

    listed = subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(root), "--list"],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert listed.returncode == 0, listed.stderr
    assert record["id"] in listed.stdout and "Script quiz" in listed.stdout

    generated = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            "--root",
            str(root),
            "--all",
            "--combined",
            "--tex-only",
            "--out",
            str(out),
        ],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert generated.returncode == 0, generated.stderr + generated.stdout
    assert (out / f"quiz-{record['id']}-score.tex").is_file()
    assert (out / "all-quizzes-score.tex").is_file()
    assert "[tex] Script quiz (1 attempt)" in generated.stdout
    assert "Combined score report" in generated.stdout
    assert "2 report(s) requested, 2 succeeded, 0 failed." in generated.stdout

    # A root with no saved quizzes is a clear, non-failing no-op.
    empty = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            "--root",
            str(tmp_path / "empty-root"),
            "--all",
            "--tex-only",
        ],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert empty.returncode == 0 and "No saved quizzes found" in empty.stdout

    # An unknown id is an error but still reports clearly.
    missing = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            "--root",
            str(root),
            "--quiz",
            "0" * 32,
            "--tex-only",
        ],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert missing.returncode == 1
    assert "Quiz not found" in missing.stdout
