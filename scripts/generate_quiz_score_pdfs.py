#!/usr/bin/env python3
"""Generate LaTeX (and PDF) Quiz Studio score reports from saved quizzes.

Reports are built from the saved quiz library in the current workspace and
written to ``<workspace>/chat/deep_question/quiz_studio/exports`` by default.
Tectonic (``tectonic`` on PATH, or ``$CUNEIFOX_TECTONIC``) compiles the LaTeX
source to PDF; when it is missing or fails, the ``.tex`` source is still saved
and the command reports the error.

Examples:
    # .tex + PDF for every saved quiz
    .venv/bin/python scripts/generate_quiz_score_pdfs.py

    # one quiz, LaTeX source only, into ./reports
    .venv/bin/python scripts/generate_quiz_score_pdfs.py --quiz <quiz-id> --tex-only --out ./reports

    # every quiz plus the combined report across all attempts
    .venv/bin/python scripts/generate_quiz_score_pdfs.py --all --combined

    # list saved quiz ids
    .venv/bin/python scripts/generate_quiz_score_pdfs.py --list
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys
from typing import Sequence

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from cuneifox.services.quiz_studio import (  # noqa: E402
    EXPORT_DIRNAME,
    QuizNotFound,
    QuizStore,
    ScoreReport,
    write_combined_score_report,
    write_quiz_score_report,
)

EPILOG = """\
Notes:
  Exports default to <quiz-studio-root>/exports. With --root, the quiz library
  is read from <root>/quizzes and exports go to <root>/exports unless --out is
  given. Exit status is 0 when every requested report was produced, 1 when a
  quiz was missing or a PDF failed to compile (its .tex is still written).
"""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="generate_quiz_score_pdfs.py",
        description=(
            "Render Quiz Studio score reports as LaTeX and compile them to PDF with Tectonic."
        ),
        epilog=EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    selection = parser.add_argument_group("what to generate")
    selection.add_argument(
        "--all",
        action="store_true",
        help="generate a report for every saved quiz (the default with no selector)",
    )
    selection.add_argument(
        "--quiz",
        metavar="QUIZ_ID",
        action="append",
        default=[],
        help="quiz id to report on; repeatable",
    )
    selection.add_argument(
        "--combined",
        action="store_true",
        help="generate one combined report across all quizzes and attempts",
    )
    selection.add_argument(
        "--list",
        action="store_true",
        help="list saved quizzes and exit without generating reports",
    )

    output = parser.add_argument_group("output")
    mode = output.add_mutually_exclusive_group()
    mode.add_argument(
        "--pdf",
        dest="build_pdf",
        action="store_true",
        help="compile each report to PDF with Tectonic (default)",
    )
    mode.add_argument(
        "--tex-only",
        dest="build_pdf",
        action="store_false",
        help="write only the .tex source and skip Tectonic",
    )
    parser.set_defaults(build_pdf=True)
    output.add_argument(
        "--no-details",
        dest="include_details",
        action="store_false",
        help="omit the question-by-question review from single-quiz reports",
    )
    parser.set_defaults(include_details=True)
    output.add_argument(
        "--out",
        metavar="DIR",
        type=Path,
        help="write exports to DIR instead of the workspace exports directory",
    )
    output.add_argument(
        "--root",
        metavar="DIR",
        type=Path,
        help="Quiz Studio root to read (the directory containing quizzes/)",
    )
    output.add_argument(
        "--timeout",
        metavar="SECONDS",
        type=float,
        default=None,
        help="Tectonic time limit per report (default: 180)",
    )
    return parser


def _list_quizzes(store: QuizStore) -> int:
    items = store.list_summaries()
    if not items:
        print("No saved quizzes found in this workspace.")
        return 0
    print(f"{'ID':32}  {'Attempts':>8}  {'Best':>5}  Title")
    for item in items:
        best = item.get("best") if isinstance(item.get("best"), dict) else None
        best_label = f"{int(best.get('percent') or 0)}%" if best else "-"
        title = " ".join(str(item.get("title") or "Quiz").split())
        print(
            f"{item.get('id', ''):32}  {int(item.get('attempt_count') or 0):>8}  "
            f"{best_label:>5}  {title}"
        )
    return 0


def _describe(report: ScoreReport) -> str:
    count = report.attempts
    return f"{count} attempt{'s' if count != 1 else ''}" if count else "no attempts yet"


def _print_report(report: ScoreReport) -> bool:
    """Print one report's outcome; returns True when the requested output exists."""
    title = " ".join(report.title.split())
    if report.ok:
        print(f"[ok] {title} ({_describe(report)})")
        print(f"     PDF: {report.pdf_path}")
        print(f"     TeX: {report.tex_path}")
        return True
    if not report.error:
        # --tex-only: no PDF was requested, the .tex is the successful output.
        print(f"[tex] {title} ({_describe(report)})")
        print(f"     TeX: {report.tex_path}")
        return True
    print(f"[failed] {title} ({_describe(report)})")
    print(f"     TeX: {report.tex_path} (LaTeX source was saved)")
    print(f"     Error: {report.error}")
    return False


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.timeout is not None and args.timeout <= 0:
        parser.error("--timeout must be a positive number of seconds")

    store = QuizStore(args.root) if args.root else QuizStore()
    if args.list:
        return _list_quizzes(store)

    selected = list(dict.fromkeys(args.quiz))
    any_selector = bool(args.all or selected or args.combined)
    run_all = bool(args.all or not any_selector)
    export_dir = Path(args.out) if args.out else store.root / EXPORT_DIRNAME
    timeout = args.timeout

    print(f"Quiz Studio root: {store.root}")
    print(f"Export directory: {export_dir}")
    if args.build_pdf:
        print("Output mode: LaTeX + PDF (Tectonic)")
    else:
        print("Output mode: LaTeX only (--tex-only)")

    requested = 0
    failures = 0

    if run_all:
        items = store.list_summaries()
        if not items:
            print("\nNo saved quizzes found. Nothing to generate.")
        for item in items:
            quiz_id = str(item.get("id") or "")
            requested += 1
            try:
                report = write_quiz_score_report(
                    store,
                    quiz_id,
                    include_details=args.include_details,
                    build_pdf=args.build_pdf,
                    timeout=timeout,
                    export_dir=export_dir,
                )
            except QuizNotFound:
                print(f"[failed] Quiz disappeared while generating: {quiz_id}")
                failures += 1
                continue
            except Exception as exc:  # noqa: BLE001 - keep going for other quizzes
                print(f"[failed] {item.get('title') or quiz_id}: {exc}")
                failures += 1
                continue
            print()
            if not _print_report(report):
                failures += 1

    for quiz_id in selected:
        requested += 1
        try:
            report = write_quiz_score_report(
                store,
                quiz_id,
                include_details=args.include_details,
                build_pdf=args.build_pdf,
                timeout=timeout,
                export_dir=export_dir,
            )
        except QuizNotFound:
            print(f"\n[failed] Quiz not found: {quiz_id}")
            failures += 1
            continue
        except Exception as exc:  # noqa: BLE001 - keep going for other quizzes
            print(f"\n[failed] {quiz_id}: {exc}")
            failures += 1
            continue
        print()
        if not _print_report(report):
            failures += 1

    if args.combined:
        requested += 1
        try:
            report = write_combined_score_report(
                store,
                build_pdf=args.build_pdf,
                timeout=timeout,
                export_dir=export_dir,
            )
        except Exception as exc:  # noqa: BLE001 - report a clear failure
            print(f"\n[failed] Combined report: {exc}")
            failures += 1
        else:
            print()
            if not _print_report(report):
                failures += 1

    if requested == 0:
        return 0
    print(
        f"\n{requested} report(s) requested, {requested - failures} succeeded, {failures} failed."
    )
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
