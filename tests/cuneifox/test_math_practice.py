"""Deterministic local math drills: answers, explanations, checker, validation."""

from __future__ import annotations

import re
from fractions import Fraction

import pytest

from cuneifox.services.math_practice import (
    ANSWER_CHECK,
    DEFAULT_QUESTIONS,
    DIFFICULTIES,
    FAMILIES,
    MAX_QUESTIONS,
    MathPracticeError,
    check_math_answer,
    generate_math_quiz,
    normalize_difficulty,
    normalize_family,
    normalize_math_value,
)
from cuneifox.services.quiz_studio.grading import grade_answer

_ARITH_CHARS = set("0123456789+-×÷() ")
_LINEAR_CHARS = set("0123456789x+-*/() ")
_QUADRATIC_CHARS = set("0123456789x^+- ")


def _eval_linear(expr: str, x: Fraction) -> Fraction:
    """Evaluate a generated linear expression at x using exact fractions."""
    assert set(expr) <= _LINEAR_CHARS, expr
    text = re.sub(r"(\d)\s*\(", r"\1*(", expr)
    text = re.sub(r"(\d)\s*x", r"\1*x", text)
    text = text.replace("x", f"Fraction({x.numerator}, {x.denominator})")
    return eval(text, {"__builtins__": {}}, {"Fraction": Fraction})  # noqa: S307


def _eval_quadratic(expr: str, root: Fraction) -> Fraction:
    assert set(expr) <= _QUADRATIC_CHARS, expr
    text = expr.replace("^", "**")
    text = re.sub(r"(\d)\s*x", r"\1*x", text)
    text = text.replace("x", f"Fraction({root.numerator}, {root.denominator})")
    return eval(text, {"__builtins__": {}}, {"Fraction": Fraction})  # noqa: S307


def _parse_solution(text: str) -> Fraction:
    return Fraction(text.strip())


def _verify_arithmetic(question: str, answer: str) -> None:
    assert question.startswith("Compute: ") and question.endswith(".")
    expr = question[len("Compute: ") : -1]
    assert set(expr) <= _ARITH_CHARS, expr
    evaluated = eval(  # noqa: S307 - only digits and +-*/() reach here
        expr.replace("×", "*").replace("÷", "/"),
        {"__builtins__": {}},
        {},
    )
    assert Fraction(evaluated) == Fraction(answer)


def _verify_percentages(question: str, answer: str) -> None:
    match = re.fullmatch(r"What is (\d+)% of (\d+)\?", question)
    if match:
        p, n = int(match.group(1)), int(match.group(2))
        assert "%" not in answer
        assert Fraction(answer) == Fraction(p * n, 100)
        return
    match = re.fullmatch(r"What percent of (\d+) is (\d+)\?", question)
    if match:
        n, part = int(match.group(1)), int(match.group(2))
        assert answer.endswith("%")
        assert Fraction(answer[:-1]) == Fraction(part * 100, n)
        return
    match = re.fullmatch(
        r"A price (increases|decreases) from (\d+) to (\d+)\. "
        r"What is the percent (increase|decrease)\?",
        question,
    )
    if match:
        direction, original, new, asked = match.groups()
        assert direction.rstrip("s") == asked
        assert answer.endswith("%")
        change = abs(int(new) - int(original))
        assert Fraction(answer[:-1]) == Fraction(change * 100, int(original))
        return
    match = re.fullmatch(
        r"After a (\d+)% (increase|decrease), the price is (\d+)\. "
        r"What was the original price\?",
        question,
    )
    if match:
        p, direction, new = int(match.group(1)), match.group(2), int(match.group(3))
        expected = Fraction(new * 100, 100 + p if direction == "increase" else 100 - p)
        assert expected.denominator == 1
        assert Fraction(answer) == expected
        return
    raise AssertionError(f"Unrecognised percentage prompt: {question!r}")


def _verify_linear(question: str, answer: str) -> None:
    assert question.startswith("Solve for x: ") and question.endswith(".")
    body = question[len("Solve for x: ") : -1]
    assert body.count(" = ") == 1, body
    left, right = body.split(" = ")
    assert answer.startswith("x = ") and " or " not in answer
    x = _parse_solution(answer[len("x = ") :])
    assert _eval_linear(left, x) == _eval_linear(right, x)


def _verify_quadratic(question: str, answer: str) -> None:
    prefix = "Solve by factoring: "
    suffix = " = 0. Give both values of x, separated by a comma."
    assert question.startswith(prefix) and question.endswith(suffix)
    expr = question[len(prefix) : -len(suffix)]
    assert " = 0" not in expr
    parts = answer.split(" or ")
    assert len(parts) == 2 and all(part.startswith("x = ") for part in parts)
    roots = [_parse_solution(part[len("x = ") :]) for part in parts]
    assert roots[0] != roots[1]
    for root in roots:
        assert _eval_quadratic(expr, root) == 0


def _verify_question(question: dict) -> None:
    prompt = question["question"]
    answer = question["correct_answer"]
    explanation = question["explanation"]
    assert question["question_type"] == "short_answer"
    assert question["answer_check"] == ANSWER_CHECK
    assert question["difficulty"] in DIFFICULTIES
    assert prompt and answer and explanation
    # Worked steps must restate the final answer exactly.
    assert answer in explanation
    if prompt.startswith("Compute: "):
        _verify_arithmetic(prompt, answer)
    elif prompt.startswith("Solve for x: "):
        _verify_linear(prompt, answer)
    elif prompt.startswith("Solve by factoring: "):
        _verify_quadratic(prompt, answer)
    else:
        _verify_percentages(prompt, answer)


@pytest.mark.parametrize("family", [*FAMILIES, "mixed"])
@pytest.mark.parametrize("difficulty", ["easy", "medium", "hard", "mixed"])
def test_generated_answers_are_correct_across_seeds(family: str, difficulty: str) -> None:
    count = 9 if family == "mixed" else 6
    for seed in range(12):
        quiz = generate_math_quiz(
            family=family, count=count, difficulty=difficulty, seed=seed
        )
        assert quiz["family"] == family
        assert quiz["seed"] == seed
        assert quiz["difficulty"] == difficulty
        assert quiz["count"] == count
        assert quiz["types"] == ["short_answer"]
        assert quiz["title"].startswith("Local math drills: ")
        assert "Offline math practice" in quiz["topic"]
        assert str(seed) in quiz["notice"] and "no AI" in quiz["notice"]
        questions = quiz["questions"]
        assert len(questions) == count
        assert [item["question_id"] for item in questions] == [
            f"q_{index}" for index in range(1, count + 1)
        ]
        prompts = [item["question"] for item in questions]
        assert len(prompts) == len(set(prompts))
        for item in questions:
            _verify_question(item)
        levels = {item["difficulty"] for item in questions}
        if difficulty == "mixed":
            assert levels == set(DIFFICULTIES)
        else:
            assert levels == {difficulty}


def test_seed_reproduces_exact_set_and_default_seed_is_reported() -> None:
    first = generate_math_quiz(family="mixed", count=7, difficulty="medium", seed=2024)
    again = generate_math_quiz(family="mixed", count=7, difficulty="medium", seed=2024)
    assert first == again
    other = generate_math_quiz(family="mixed", count=7, difficulty="medium", seed=2025)
    assert other["questions"] != first["questions"]

    default = generate_math_quiz(family="arithmetic", count=DEFAULT_QUESTIONS, difficulty="easy")
    assert isinstance(default["seed"], int) and 0 <= default["seed"] < 2**63
    assert str(default["seed"]) in default["notice"]
    replayed = generate_math_quiz(
        family="arithmetic",
        count=DEFAULT_QUESTIONS,
        difficulty="easy",
        seed=default["seed"],
    )
    assert replayed["questions"] == default["questions"]
    assert replayed["notice"] == default["notice"]


@pytest.mark.parametrize(
    ("expected", "given", "want"),
    [
        ("12", "12", True),
        ("12", " 12.0 ", True),
        ("12", "24/2", True),
        ("12", "12a", False),
        ("3/4", "0.75", True),
        ("0.75", "3/4", True),
        ("-3/4", "−0.75", True),
        ("1/2", ".5", True),
        ("1/3", "0.333", False),
        ("1", "1/0", False),
        ("1/0", "1", False),
        ("x = 3", "3", True),
        ("x = 3", "x=3", True),
        ("x = 3", "X = 3.0", True),
        ("x = 3", "3/1", True),
        ("x = 3", "x = 4", False),
        ("x = 3", "y = 3", False),
        ("x = 3/4", "0.75", True),
        ("x = 3/4", "x = 0.75", True),
        ("x = 2 or x = 3", "3, 2", True),
        ("x = 2 or x = 3", "x = 3, x = 2", True),
        ("x = 2 or x = 3", "2 and 3", True),
        ("x = 2 or x = 3", "2, 3, 4", False),
        ("x = 2 or x = 3", "2", False),
        ("x = 2 or x = 3", "2.5, 3", False),
        ("25%", "25", True),
        ("25%", "25%", True),
        ("25%", "25 %", True),
        ("25%", "0.25", False),
        ("25%", "24", False),
        ("20", "20%", False),
        ("3", "", False),
        ("3", None, False),
        ("3", "abc", False),
        ("3", "3 + 0", False),
        ("x = 5", "5.", True),
        ("3", "$3$", True),
    ],
)
def test_check_math_answer_accepts_equivalent_forms(
    expected, given, want: bool
) -> None:
    assert check_math_answer(expected, given) is want


def test_normalize_math_value_and_generated_answers_check_out() -> None:
    assert normalize_math_value("0.75") == "3/4"
    assert normalize_math_value("12") == "12"
    assert normalize_math_value("-6/4") == "-3/2"
    assert normalize_math_value("1.5") == "3/2"
    assert normalize_math_value("abc") is None
    assert normalize_math_value("1/0") is None

    for family in FAMILIES:
        for seed in range(5):
            quiz = generate_math_quiz(
                family=family, count=8, difficulty="mixed", seed=seed
            )
            for question in quiz["questions"]:
                answer = question["correct_answer"]
                if answer.endswith("%"):
                    variants = [answer, answer[:-1]]
                elif answer.startswith("x = ") and " or " in answer:
                    roots = [part[len("x = ") :] for part in answer.split(" or ")]
                    variants = [", ".join(reversed(roots)), " and ".join(roots), answer]
                elif answer.startswith("x = "):
                    body = answer[len("x = ") :]
                    variants = [body, answer, body.replace("/", " / ")]
                else:
                    variants = [answer]
                for candidate in variants:
                    assert check_math_answer(answer, candidate), (
                        family,
                        seed,
                        answer,
                        candidate,
                    )
                assert not check_math_answer(answer, "not-a-number")


def test_settings_validation_and_aliases() -> None:
    assert normalize_family("One Step Equations") == "one_step"
    assert normalize_family("percent") == "percentages"
    assert normalize_family("") == "mixed"
    assert normalize_difficulty("Moderate") == "medium"
    assert normalize_difficulty("beginner") == "easy"
    assert normalize_difficulty("mixed") == "mixed"
    assert normalize_difficulty("") == "medium"

    for kwargs in (
        {"count": 0},
        {"count": MAX_QUESTIONS + 1},
        {"count": True},
        {"family": "geometry"},
        {"difficulty": "impossible"},
        {"seed": -1},
        {"seed": 2**63},
        {"seed": True},
    ):
        with pytest.raises(MathPracticeError):
            generate_math_quiz(**kwargs)

    defaults = generate_math_quiz(seed=1)
    assert defaults["family"] == "mixed"
    assert defaults["difficulty"] == "medium"
    assert defaults["count"] == DEFAULT_QUESTIONS


def test_quiz_grading_uses_the_math_checker_only_for_marked_questions() -> None:
    marked = {
        "question_type": "short_answer",
        "correct_answer": "x = 3/4",
        "answer_check": "math",
    }
    assert grade_answer(marked, "0.75")[0] is True
    assert grade_answer(marked, "x = 0.75")[0] is True
    assert grade_answer(marked, "7/10")[0] is False

    roots = {
        "question_type": "short_answer",
        "correct_answer": "x = 2 or x = 5",
        "answer_check": "math",
    }
    assert grade_answer(roots, "5, 2")[0] is True

    percent = {
        "question_type": "short_answer",
        "correct_answer": "25%",
        "answer_check": "math",
    }
    assert grade_answer(percent, "25")[0] is True

    plain = {"question_type": "short_answer", "correct_answer": "Paris"}
    assert grade_answer(plain, "paris")[0] is True
    assert grade_answer(plain, "x = Paris")[0] is False
