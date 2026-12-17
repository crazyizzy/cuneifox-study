"""Quiz Studio: AI-generated quizzes with a saved library and attempt history."""

from .generator import QuizGenerationError, QuizRequest, generate_quiz, plan_question_types
from .grading import (
    QUESTION_TYPES,
    grade_attempt,
    normalize_question_type,
    normalize_quiz_difficulty,
)
from .score_pdf import (
    EXPORT_DIRNAME,
    ScoreReport,
    build_combined_report_latex,
    build_quiz_report_latex,
    combined_report_paths,
    escape_latex,
    quiz_report_paths,
    report_needs_refresh,
    write_combined_score_report,
    write_quiz_score_report,
)
from .store import QuizNotFound, QuizStore, quiz_studio_root, summarize

__all__ = [
    "EXPORT_DIRNAME",
    "QUESTION_TYPES",
    "QuizGenerationError",
    "QuizNotFound",
    "QuizRequest",
    "QuizStore",
    "ScoreReport",
    "build_combined_report_latex",
    "build_quiz_report_latex",
    "combined_report_paths",
    "escape_latex",
    "generate_quiz",
    "grade_attempt",
    "normalize_question_type",
    "normalize_quiz_difficulty",
    "plan_question_types",
    "quiz_report_paths",
    "quiz_studio_root",
    "report_needs_refresh",
    "summarize",
    "write_combined_score_report",
    "write_quiz_score_report",
]
