"""Deterministic, offline math practice drills.

Everything in this module is standard-library only. A drill set is generated
from a seeded ``random.Random``: every answer is correct by construction (the
equation or expression is built from the solution), and the worked steps are
derived from the same numbers. No model, network, or user data is involved.

The module also exposes the exact answer normalizer used by Quiz Studio to
accept equivalent forms such as ``3/4`` and ``0.75``, ``x = 3`` and ``3``, or
``x = 2 or x = 3`` and ``3, 2``. The checker never evaluates user input; it
only parses numbers and fractions, so malformed answers simply count as wrong.
"""

from __future__ import annotations

import math
import random
import re
import secrets
import unicodedata
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from typing import Any

ANSWER_CHECK = "math"
DEFAULT_QUESTIONS = 10
MAX_QUESTIONS = 15
MIXED = "mixed"
DIFFICULTIES: tuple[str, ...] = ("easy", "medium", "hard")
MATH_DIFFICULTIES: tuple[str, ...] = (*DIFFICULTIES, MIXED)

FAMILY_ARITHMETIC = "arithmetic"
FAMILY_PERCENTAGES = "percentages"
FAMILY_ONE_STEP = "one_step"
FAMILY_TWO_STEP = "two_step"
FAMILY_DISTRIBUTIVE = "distributive"
FAMILY_BOTH_SIDES = "both_sides"
FAMILY_QUADRATICS = "quadratics"

FAMILIES: tuple[str, ...] = (
    FAMILY_ARITHMETIC,
    FAMILY_PERCENTAGES,
    FAMILY_ONE_STEP,
    FAMILY_TWO_STEP,
    FAMILY_DISTRIBUTIVE,
    FAMILY_BOTH_SIDES,
    FAMILY_QUADRATICS,
)

FAMILY_LABELS: dict[str, str] = {
    FAMILY_ARITHMETIC: "Arithmetic",
    FAMILY_PERCENTAGES: "Percentages",
    FAMILY_ONE_STEP: "One-step equations",
    FAMILY_TWO_STEP: "Two-step equations",
    FAMILY_DISTRIBUTIVE: "Distributive property",
    FAMILY_BOTH_SIDES: "Variables on both sides",
    FAMILY_QUADRATICS: "Factorable quadratics",
    MIXED: "Mixed review",
}

_FAMILY_ALIASES: dict[str, str] = {
    "mixed": MIXED,
    "mixed_review": MIXED,
    "all": MIXED,
    "review": MIXED,
    "arithmetic": FAMILY_ARITHMETIC,
    "number_operations": FAMILY_ARITHMETIC,
    "operations": FAMILY_ARITHMETIC,
    "percent": FAMILY_PERCENTAGES,
    "percentage": FAMILY_PERCENTAGES,
    "percentages": FAMILY_PERCENTAGES,
    "one_step": FAMILY_ONE_STEP,
    "one_step_equations": FAMILY_ONE_STEP,
    "one_step_linear": FAMILY_ONE_STEP,
    "two_step": FAMILY_TWO_STEP,
    "two_step_equations": FAMILY_TWO_STEP,
    "two_step_linear": FAMILY_TWO_STEP,
    "distributive": FAMILY_DISTRIBUTIVE,
    "distributive_property": FAMILY_DISTRIBUTIVE,
    "distributive_equations": FAMILY_DISTRIBUTIVE,
    "both_sides": FAMILY_BOTH_SIDES,
    "variables_both_sides": FAMILY_BOTH_SIDES,
    "variables_on_both_sides": FAMILY_BOTH_SIDES,
    "quadratic": FAMILY_QUADRATICS,
    "quadratics": FAMILY_QUADRATICS,
    "factorable_quadratics": FAMILY_QUADRATICS,
}

_DIFFICULTY_ALIASES: dict[str, str] = {
    "easy": "easy",
    "simple": "easy",
    "beginner": "easy",
    "basic": "easy",
    "medium": "medium",
    "moderate": "medium",
    "intermediate": "medium",
    "normal": "medium",
    "hard": "hard",
    "difficult": "hard",
    "advanced": "hard",
    "challenging": "hard",
    "mixed": MIXED,
    "auto": MIXED,
    "any": MIXED,
    "adapt": MIXED,
    "adaptive": MIXED,
}

_MAX_SEED = (1 << 63) - 1


class MathPracticeError(ValueError):
    """Invalid settings for the local math drill generator."""


def _slug_key(value: Any) -> str:
    return re.sub(r"[\s\-]+", "_", str(value or "").strip().lower())


def normalize_family(value: Any) -> str:
    """Map a family id or alias onto a canonical local math topic."""
    key = _slug_key(value)
    if not key:
        return MIXED
    resolved = _FAMILY_ALIASES.get(key)
    if resolved is None:
        choices = ", ".join((*FAMILIES, MIXED))
        raise MathPracticeError(
            f"Unknown local math topic {value!r}. Choose one of: {choices}."
        )
    return resolved


def normalize_difficulty(value: Any) -> str:
    """Map a difficulty id or alias onto easy|medium|hard|mixed."""
    key = _slug_key(value)
    if not key:
        return "medium"
    resolved = _DIFFICULTY_ALIASES.get(key)
    if resolved is None:
        choices = ", ".join(MATH_DIFFICULTIES)
        raise MathPracticeError(
            f"Unknown difficulty {value!r}. Choose one of: {choices}."
        )
    return resolved


# ---------------------------------------------------------------------------
# Formatting helpers
# ---------------------------------------------------------------------------


def _frac(value: Any) -> Fraction:
    return value if isinstance(value, Fraction) else Fraction(value)


def _frac_text(value: Any) -> str:
    number = _frac(value)
    if number.denominator == 1:
        return str(number.numerator)
    return f"{number.numerator}/{number.denominator}"


def _grouped(value: Any) -> str:
    """Parenthesize negative numbers and fractions, e.g. ``(-3/2)``."""
    text = _frac_text(value)
    if text.isdigit():
        return text
    return f"({text})"


def _linear(coef: int, const: int, var: str = "x") -> str:
    """Format ``coef*var + const`` with clean signs, e.g. ``-2x + 5``."""
    if coef == 0:
        return str(const)
    if coef == 1:
        head = var
    elif coef == -1:
        head = f"-{var}"
    else:
        head = f"{coef}{var}"
    if const == 0:
        return head
    if const > 0:
        return f"{head} + {const}"
    return f"{head} - {-const}"


def _plus_term(value: int) -> str:
    if value == 0:
        return ""
    return f"+ {value}" if value > 0 else f"- {-value}"


def _shifted_x(const: int, var: str = "x") -> str:
    if const == 0:
        return var
    return f"{var} + {const}" if const > 0 else f"{var} - {-const}"


def _distributed(coef: int, const: int) -> str:
    return f"{coef}({_shifted_x(const)})"


def _shifted_value(value: Fraction, const: int) -> str:
    """Substitute ``value`` for x inside ``(x + const)``."""
    head = _frac_text(value)
    if const == 0:
        return head
    return f"{head} + {const}" if const > 0 else f"{head} - {-const}"


def _linear_check(coef: int, const: int, x: Fraction) -> str:
    """Show ``coef × x + const`` with the solved value substituted."""
    if coef == 1:
        head = _grouped(x)
    else:
        head = f"{coef} × {_grouped(x)}"
    if const == 0:
        return head
    return f"{head} {_plus_term(const)}"


def _product_text(coef: int, x: Fraction) -> str:
    return f"{coef} × {_grouped(x)}"


def _quadratic_expr(b: int, c: int) -> str:
    parts = ["x^2"]
    if b:
        if b == 1:
            parts.append("+ x")
        elif b == -1:
            parts.append("- x")
        elif b > 0:
            parts.append(f"+ {b}x")
        else:
            parts.append(f"- {-b}x")
    if c:
        parts.append(f"+ {c}" if c > 0 else f"- {-c}")
    return " ".join(parts)


def _quadratic_check(b: int, c: int, root: int) -> str:
    terms = [f"({root})^2"]
    if b:
        terms.append(f"{_plus_term(b)} × ({root})")
    if c:
        terms.append(_plus_term(c))
    return " ".join(terms) + " = 0"


def _factor_for_root(root: int) -> str:
    if root > 0:
        return f"(x - {root})"
    return f"(x + {-root})"


def _factor_equation(root: int) -> str:
    if root > 0:
        return f"x - {root} = 0 gives x = {root}"
    return f"x + {-root} = 0 gives x = {root}"


def _decimal_text(value: Fraction) -> str:
    """Exact decimal text for the terminating decimals used in percent drills."""
    number = _frac(value)
    if number.denominator == 1:
        return str(number.numerator)
    text = format(Decimal(number.numerator) / Decimal(number.denominator), "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text


def _solution_answer(x: Fraction) -> str:
    return f"x = {_frac_text(x)}"


def _question(prompt: str, answer: str, explanation: str) -> dict[str, str]:
    return {
        "question": prompt,
        "correct_answer": answer,
        "explanation": explanation,
    }


# ---------------------------------------------------------------------------
# Arithmetic
# ---------------------------------------------------------------------------


def _decompose(value: int) -> list[int]:
    """Split a positive integer into non-zero place-value chunks."""
    parts: list[int] = []
    remaining = value
    for place in (1000, 100, 10):
        chunk = (remaining // place) * place
        if chunk:
            parts.append(chunk)
            remaining -= chunk
    if remaining:
        parts.append(remaining)
    return parts


def _arith_add_sub(rng: random.Random, difficulty: str, op: str) -> dict[str, str]:
    if difficulty == "easy":
        a = rng.randint(12, 89)
        b = rng.randint(12, 89)
    elif difficulty == "medium":
        a = rng.randint(123, 789)
        b = rng.randint(123, 789)
    else:
        a = rng.randint(234, 987)
        b = rng.randint(234, 987)
    if op == "-" and a < b:
        a, b = b, a
    chunks = _decompose(b)
    verb = "Add" if op == "+" else "Subtract"
    if len(chunks) <= 1:
        answer = a + b if op == "+" else a - b
        explanation = f"{verb} {a} {op} {b} = {answer}."
    else:
        steps: list[str] = []
        current = a
        for chunk in chunks:
            nxt = current + chunk if op == "+" else current - chunk
            steps.append(f"{current} {op} {chunk} = {nxt}")
            current = nxt
        answer = current
        explanation = (
            f"{verb} {b} in place-value chunks: " + "; ".join(steps) + "."
        )
    explanation = f"{explanation} So {a} {op} {b} = {answer}."
    return _question(f"Compute: {a} {op} {b}.", str(answer), explanation)


def _arith_multiply(rng: random.Random, difficulty: str) -> dict[str, str]:
    if difficulty == "easy":
        a = rng.randint(2, 9)
        b = rng.randint(12, 29)
    elif difficulty == "medium":
        a = rng.randint(12, 29)
        b = rng.randint(12, 29)
    else:
        a = rng.randint(21, 49)
        b = rng.randint(12, 29)
    while b % 10 == 0:
        b = rng.randint(12, 29)
    tens = (b // 10) * 10
    ones = b - tens
    p1 = a * tens
    p2 = a * ones
    answer = p1 + p2
    explanation = (
        f"Split {b} into {tens} + {ones}: {a} × {tens} = {p1} and "
        f"{a} × {ones} = {p2}. Add the partial products: "
        f"{p1} + {p2} = {answer}. So {a} × {b} = {answer}."
    )
    return _question(f"Compute: {a} × {b}.", str(answer), explanation)


def _arith_divide(rng: random.Random, difficulty: str) -> dict[str, str]:
    if difficulty == "easy":
        divisor = rng.randint(2, 9)
        quotient = rng.randint(2, 9)
    elif difficulty == "medium":
        divisor = rng.randint(3, 12)
        quotient = rng.randint(11, 30)
    else:
        divisor = rng.randint(11, 25)
        quotient = rng.randint(11, 40)
    dividend = divisor * quotient
    explanation = (
        f"Use the related multiplication: {divisor} × {quotient} = {dividend}. "
        f"So {dividend} ÷ {divisor} = {quotient}."
    )
    return _question(f"Compute: {dividend} ÷ {divisor}.", str(quotient), explanation)


def _arith_order(rng: random.Random, difficulty: str) -> dict[str, str]:
    if difficulty == "medium":
        kind = rng.choice(
            ("mult_first_add", "mult_first_sub", "parens_add", "parens_sub")
        )
        if kind == "mult_first_add":
            a = rng.randint(5, 40)
            b = rng.randint(2, 9)
            c = rng.randint(2, 9)
            product = b * c
            answer = a + product
            prompt = f"Compute: {a} + {b} × {c}."
            explanation = (
                f"Multiply before adding: {b} × {c} = {product}. "
                f"Then {a} + {product} = {answer}. So the answer is {answer}."
            )
        elif kind == "mult_first_sub":
            b = rng.randint(3, 9)
            c = rng.randint(3, 9)
            product = b * c
            a = rng.randint(2, product - 1)
            answer = product - a
            prompt = f"Compute: {b} × {c} - {a}."
            explanation = (
                f"Multiply before subtracting: {b} × {c} = {product}. "
                f"Then {product} - {a} = {answer}. So the answer is {answer}."
            )
        elif kind == "parens_add":
            a = rng.randint(2, 9)
            b = rng.randint(2, 9)
            c = rng.randint(2, 9)
            total = a + b
            answer = total * c
            prompt = f"Compute: ({a} + {b}) × {c}."
            explanation = (
                f"Work inside the parentheses first: {a} + {b} = {total}. "
                f"Then {total} × {c} = {answer}. So the answer is {answer}."
            )
        else:
            a = rng.randint(6, 20)
            b = rng.randint(2, a - 1)
            c = rng.randint(2, 9)
            diff = a - b
            answer = diff * c
            prompt = f"Compute: ({a} - {b}) × {c}."
            explanation = (
                f"Work inside the parentheses first: {a} - {b} = {diff}. "
                f"Then {diff} × {c} = {answer}. So the answer is {answer}."
            )
        return _question(prompt, str(answer), explanation)

    kind = rng.choice(("nested", "three_term", "paren_then_sub"))
    if kind == "nested":
        a = rng.randint(5, 40)
        b = rng.randint(2, 9)
        c = rng.randint(10, 25)
        d = rng.randint(1, c - 1)
        inner = c - d
        product = b * inner
        answer = a + product
        prompt = f"Compute: {a} + {b} × ({c} - {d})."
        explanation = (
            f"Parentheses first: {c} - {d} = {inner}. "
            f"Then multiply: {b} × {inner} = {product}. "
            f"Finally add: {a} + {product} = {answer}. So the answer is {answer}."
        )
    elif kind == "three_term":
        a = rng.randint(2, 9)
        b = rng.randint(2, 9)
        c = rng.randint(2, 9)
        d = rng.randint(2, 9)
        p1 = a * b
        p2 = c * d
        answer = p1 + p2
        prompt = f"Compute: {a} × {b} + {c} × {d}."
        explanation = (
            f"Do both multiplications first: {a} × {b} = {p1} and "
            f"{c} × {d} = {p2}. Then add: {p1} + {p2} = {answer}. "
            f"So the answer is {answer}."
        )
    else:
        a = rng.randint(3, 9)
        b = rng.randint(3, 9)
        c = rng.randint(2, 9)
        total = a + b
        product = total * c
        d = rng.randint(2, product - 1)
        answer = product - d
        prompt = f"Compute: ({a} + {b}) × {c} - {d}."
        explanation = (
            f"Parentheses first: {a} + {b} = {total}. "
            f"Then multiply: {total} × {c} = {product}. "
            f"Finally subtract: {product} - {d} = {answer}. So the answer is {answer}."
        )
    return _question(prompt, str(answer), explanation)


def _generate_arithmetic(rng: random.Random, difficulty: str) -> dict[str, str]:
    if difficulty == "easy":
        kind = rng.choice(("add", "sub", "multiply", "divide"))
    elif difficulty == "medium":
        kind = rng.choice(("add", "sub", "multiply", "divide", "order"))
    else:
        kind = rng.choice(("add", "sub", "multiply", "divide", "order", "order"))
    if kind in ("add", "sub"):
        return _arith_add_sub(rng, difficulty, "+" if kind == "add" else "-")
    if kind == "multiply":
        return _arith_multiply(rng, difficulty)
    if kind == "divide":
        return _arith_divide(rng, difficulty)
    return _arith_order(rng, difficulty)


# ---------------------------------------------------------------------------
# Percentages
# ---------------------------------------------------------------------------


def _percent_of(rng: random.Random, difficulty: str) -> dict[str, str]:
    if difficulty == "easy":
        p = rng.choice((10, 20, 25, 50))
        n = rng.randint(1, 10) * 20
    elif difficulty == "medium":
        p = rng.choice((5, 10, 15, 20, 25, 30, 40, 60, 75, 80))
        unit = 100 // math.gcd(p, 100)
        n = rng.randint(2, 12) * unit
    else:
        p = rng.randint(3, 97)
        while p % 10 == 0:
            p = rng.randint(3, 97)
        unit = 100 // math.gcd(p, 100)
        n = rng.randint(2, 10) * unit
    answer = p * n // 100
    decimal = _decimal_text(Fraction(p, 100))
    explanation = (
        f"{p}% means {p} out of 100, or {decimal}. "
        f"Multiply: {decimal} × {n} = {answer}. So {p}% of {n} is {answer}."
    )
    return _question(f"What is {p}% of {n}?", str(answer), explanation)


def _percent_ratio(rng: random.Random, difficulty: str) -> dict[str, str]:
    if difficulty == "easy":
        p = rng.choice((10, 20, 25, 50))
    elif difficulty == "medium":
        p = rng.choice((5, 10, 20, 25, 50, 75))
    else:
        p = rng.randint(2, 96)
        while p % 10 == 0:
            p = rng.randint(2, 96)
    unit = 100 // math.gcd(p, 100)
    n = rng.randint(2, 10) * unit
    part = p * n // 100
    answer = f"{p}%"
    explanation = (
        f"Write the part over the whole: {part}/{n}. "
        f"{part}/{n} = {p}/100 = {p}%. Check: {p}% of {n} = {part}. "
        f"So the answer is {answer}."
    )
    return _question(f"What percent of {n} is {part}?", answer, explanation)


def _percent_change(rng: random.Random, difficulty: str) -> dict[str, str]:
    if difficulty == "easy":
        p = rng.choice((10, 20, 25, 50))
    elif difficulty == "medium":
        p = rng.choice((5, 10, 20, 25, 50, 75))
    else:
        p = rng.randint(2, 90)
        while p % 10 == 0:
            p = rng.randint(2, 90)
    unit = 100 // math.gcd(p, 100)
    original = rng.randint(2, 10) * unit
    change = original * p // 100
    answer = f"{p}%"
    if rng.random() < 0.5:
        new = original + change
        prompt = (
            f"A price increases from {original} to {new}. "
            "What is the percent increase?"
        )
        explanation = (
            f"The increase is {new} - {original} = {change}. "
            f"Divide by the original amount: {change}/{original} = {p}/100, "
            f"so the percent increase is {p}%."
        )
    else:
        new = original - change
        prompt = (
            f"A price decreases from {original} to {new}. "
            "What is the percent decrease?"
        )
        explanation = (
            f"The decrease is {original} - {new} = {change}. "
            f"Divide by the original amount: {change}/{original} = {p}/100, "
            f"so the percent decrease is {p}%."
        )
    return _question(prompt, answer, f"{explanation} So the answer is {answer}.")


def _percent_reverse(rng: random.Random, difficulty: str) -> dict[str, str]:
    if difficulty == "easy":
        p = rng.choice((10, 20, 25, 50))
    elif difficulty == "medium":
        p = rng.choice((5, 10, 20, 25, 50, 75))
    else:
        p = rng.randint(2, 90)
        while p % 10 == 0:
            p = rng.randint(2, 90)
    unit = 100 // math.gcd(p, 100)
    original = rng.randint(2, 10) * unit
    change = original * p // 100
    if rng.random() < 0.5:
        new = original + change
        percentage = 100 + p
        prompt = (
            f"After a {p}% increase, the price is {new}. "
            "What was the original price?"
        )
        relation = f"The new price is 100% + {p}% = {percentage}% of the original price."
    else:
        new = original - change
        percentage = 100 - p
        prompt = (
            f"After a {p}% decrease, the price is {new}. "
            "What was the original price?"
        )
        relation = f"The new price is 100% - {p}% = {percentage}% of the original price."
    factor = Fraction(percentage, 100)
    factor_text = _decimal_text(factor)
    explanation = (
        f"{relation} {percentage}% = {factor_text}. "
        f"Divide: {new} ÷ {factor_text} = {original}. "
        f"So the original price was {original}."
    )
    return _question(prompt, str(original), explanation)


def _generate_percentages(rng: random.Random, difficulty: str) -> dict[str, str]:
    if difficulty == "easy":
        kind = rng.choice(("of", "ratio"))
    elif difficulty == "medium":
        kind = rng.choice(("of", "ratio", "change"))
    else:
        kind = rng.choice(("of", "ratio", "change", "reverse"))
    if kind == "of":
        return _percent_of(rng, difficulty)
    if kind == "ratio":
        return _percent_ratio(rng, difficulty)
    if kind == "change":
        return _percent_change(rng, difficulty)
    return _percent_reverse(rng, difficulty)


# ---------------------------------------------------------------------------
# Linear equations
# ---------------------------------------------------------------------------


def _one_step(rng: random.Random, difficulty: str) -> dict[str, str]:
    if difficulty == "easy":
        kind = rng.choice(("add", "sub", "mul", "div"))
    elif difficulty == "medium":
        kind = rng.choice(("add", "sub", "mul", "div", "coef_minus"))
    else:
        kind = rng.choice(("add", "sub", "mul", "mul_fraction", "div", "coef_minus"))

    if kind == "add":
        if difficulty == "easy":
            x = Fraction(rng.randint(1, 20))
            a = rng.randint(2, 20)
        elif difficulty == "medium":
            x = Fraction(rng.randint(-15, 15))
            a = rng.choice([v for v in range(-20, 21) if v != 0])
        else:
            x = Fraction(rng.randint(-25, 25))
            a = rng.choice([v for v in range(-30, 31) if v != 0])
        b = x + a
        prompt = f"Solve for x: {_linear(1, a)} = {_frac_text(b)}."
        if a > 0:
            step = f"Subtract {a} from both sides: x = {_frac_text(b)} - {a} = {_frac_text(x)}."
        else:
            step = f"Add {-a} to both sides: x = {_frac_text(b)} + {-a} = {_frac_text(x)}."
        check = (
            f"Check: {_frac_text(x)} + {a} = {_frac_text(b)}."
            if a > 0
            else f"Check: {_frac_text(x)} - {-a} = {_frac_text(b)}."
        )
        answer = _solution_answer(x)
        return _question(prompt, answer, f"{step} {check} So {answer}.")

    if kind == "sub":
        if difficulty == "easy":
            x = Fraction(rng.randint(1, 20))
            a = rng.randint(2, 20)
        elif difficulty == "medium":
            x = Fraction(rng.randint(-15, 15))
            a = rng.randint(2, 20)
        else:
            x = Fraction(rng.randint(-25, 25))
            a = rng.randint(2, 30)
        b = x - a
        answer = _solution_answer(x)
        prompt = f"Solve for x: x - {a} = {_frac_text(b)}."
        explanation = (
            f"Add {a} to both sides: x = {_frac_text(b)} + {a} = {_frac_text(x)}. "
            f"Check: {_frac_text(x)} - {a} = {_frac_text(b)}. So {answer}."
        )
        return _question(prompt, answer, explanation)

    if kind == "coef_minus":
        if difficulty == "medium":
            x = Fraction(rng.randint(-15, 15))
            a = rng.randint(5, 25)
        else:
            x = Fraction(rng.randint(-25, 25))
            a = rng.randint(5, 35)
        b = a - x
        while b == 0:
            x = Fraction(rng.randint(-25, 25))
            b = a - x
        answer = _solution_answer(x)
        prompt = f"Solve for x: {a} - x = {_frac_text(b)}."
        if b > 0:
            isolate = (
                f"Subtract {_frac_text(b)} from both sides: "
                f"x = {a} - {_frac_text(b)} = {_frac_text(x)}."
            )
        elif b < 0:
            isolate = (
                f"Add {_frac_text(-b)} to both sides: "
                f"x = {a} + {_frac_text(-b)} = {_frac_text(x)}."
            )
        else:  # pragma: no cover - guarded by the shuffle loop above
            isolate = f"x = {a}."
        explanation = (
            f"Add x to both sides: {a} = {_linear(1, int(b))}. "
            f"{isolate} Check: {a} - {_grouped(x)} = {_frac_text(b)}. So {answer}."
        )
        return _question(prompt, answer, explanation)

    if kind == "mul":
        if difficulty == "easy":
            a = rng.randint(2, 9)
            x = Fraction(rng.randint(1, 12))
        elif difficulty == "medium":
            a = rng.choice([*range(-9, -1), *range(2, 10)])
            x = Fraction(rng.randint(-12, 12))
        else:
            a = rng.randint(2, 9)
            x = Fraction(rng.randint(-12, 12))
        b = a * x
        answer = _solution_answer(x)
        prompt = f"Solve for x: {_linear(a, 0)} = {_frac_text(b)}."
        explanation = (
            f"Divide both sides by {a}: x = {_grouped(b)} ÷ {_grouped(a)} = {_frac_text(x)}. "
            f"Check: {_product_text(a, x)} = {_frac_text(b)}. So {answer}."
        )
        return _question(prompt, answer, explanation)

    if kind == "mul_fraction":
        q = rng.randint(2, 4)
        p = rng.randint(1, 9)
        while math.gcd(p, q) != 1 or p % q == 0:
            p = rng.randint(1, 9)
        a = rng.choice([v for v in range(2, 10) if v % q == 0])
        x = Fraction(p, q) * rng.choice((-1, 1))
        b = a * x
        answer = _solution_answer(x)
        prompt = f"Solve for x: {_linear(a, 0)} = {_frac_text(b)}."
        explanation = (
            f"Divide both sides by {a}: x = {_grouped(b)} ÷ {a} = "
            f"{_frac_text(b)}/{a} = {_frac_text(x)}. "
            f"Check: {_product_text(a, x)} = {_frac_text(b)}. So {answer}."
        )
        return _question(prompt, answer, explanation)

    # kind == "div"
    if difficulty == "easy":
        a = rng.randint(2, 9)
        b = rng.randint(2, 9)
    elif difficulty == "medium":
        a = rng.randint(2, 9)
        b = rng.choice([v for v in range(-12, 13) if v != 0])
    else:
        a = rng.randint(2, 12)
        b = rng.choice([v for v in range(-15, 16) if v != 0])
    x = Fraction(a * b)
    answer = _solution_answer(x)
    prompt = f"Solve for x: x/{a} = {b}."
    explanation = (
        f"Multiply both sides by {a}: x = {b} × {a} = {_frac_text(x)}. "
        f"Check: {_frac_text(x)} ÷ {a} = {b}. So {answer}."
    )
    return _question(prompt, answer, explanation)


def _two_step(rng: random.Random, difficulty: str) -> dict[str, str]:
    if difficulty == "easy":
        a = rng.randint(2, 9)
        x = Fraction(rng.randint(1, 12))
        b = rng.randint(1, 15)
    elif difficulty == "medium":
        a = rng.randint(2, 9)
        x = Fraction(rng.randint(-12, 12))
        while x == 0:
            x = Fraction(rng.randint(-12, 12))
        b = rng.choice([v for v in range(-20, 21) if v != 0])
    else:
        if rng.random() < 0.5:
            q = rng.randint(2, 4)
            p = rng.randint(1, 9)
            while math.gcd(p, q) != 1 or p % q == 0:
                p = rng.randint(1, 9)
            x = Fraction(p, q) * rng.choice((-1, 1))
            a = rng.choice([v for v in range(2, 10) if v % q == 0])
        else:
            a = rng.randint(2, 9)
            x = Fraction(rng.randint(-15, 15))
            while x == 0:
                x = Fraction(rng.randint(-15, 15))
        b = rng.choice([v for v in range(-20, 21) if v != 0])
    c = a * x + b
    c_int = int(c)
    answer = _solution_answer(x)
    product = _frac_text(a * x)
    if b > 0:
        isolate = f"Subtract {b} from both sides: {a}x = {c_int} - {b} = {product}."
    else:
        isolate = f"Add {-b} to both sides: {a}x = {c_int} + {-b} = {product}."
    explanation = (
        f"{isolate} Divide both sides by {a}: x = {_grouped(a * x)} ÷ {a} = "
        f"{_frac_text(x)}. Check: {_product_text(a, x)} {_plus_term(b)} = {c_int}. "
        f"So {answer}."
    )
    return _question(f"Solve for x: {_linear(a, b)} = {c_int}.", answer, explanation)


def _distributive(rng: random.Random, difficulty: str) -> dict[str, str]:
    if difficulty == "easy":
        a = rng.randint(2, 9)
        b = rng.randint(1, 9)
        x = Fraction(rng.randint(1, 12))
        c = a * (x + b)
        c_int = int(c)
        answer = _solution_answer(x)
        prompt = f"Solve for x: {_distributed(a, b)} = {c_int}."
        constant = a * b
        isolate = (
            f"Subtract {constant} from both sides: "
            f"{a}x = {c_int} - {constant} = {c_int - constant}."
            if constant > 0
            else f"Add {-constant} to both sides: "
            f"{a}x = {c_int} + {-constant} = {c_int - constant}."
        )
        explanation = (
            f"Distribute {a}: {_linear(a, constant)} = {c_int}. {isolate} "
            f"Divide both sides by {a}: x = {_grouped(a * x)} ÷ {a} = {_frac_text(x)}. "
            f"Check: {a}({_shifted_value(x, b)}) = {c_int}. So {answer}."
        )
        return _question(prompt, answer, explanation)

    if difficulty == "medium":
        a = rng.randint(2, 9)
        x = Fraction(rng.randint(-12, 12))
        b = rng.choice([*range(-9, 0), *range(1, 10)])
        while x + b == 0:
            b = rng.choice([*range(-9, 0), *range(1, 10)])
            x = Fraction(rng.randint(-12, 12))
        c_int = int(a * (x + b))
        answer = _solution_answer(x)
        prompt = f"Solve for x: {_distributed(a, b)} = {c_int}."
        constant = a * b
        isolate = (
            f"Subtract {constant} from both sides: "
            f"{a}x = {c_int} - {constant} = {c_int - constant}."
            if constant > 0
            else f"Add {-constant} to both sides: "
            f"{a}x = {c_int} + {-constant} = {c_int - constant}."
        )
        explanation = (
            f"Distribute {a}: {_linear(a, constant)} = {c_int}. {isolate} "
            f"Divide both sides by {a}: x = {_grouped(a * x)} ÷ {a} = {_frac_text(x)}. "
            f"Check: {a}({_shifted_value(x, b)}) = {c_int}. So {answer}."
        )
        return _question(prompt, answer, explanation)

    a = rng.randint(2, 9)
    if rng.random() < 0.5:
        q = rng.randint(2, 4)
        p = rng.randint(1, 9)
        while math.gcd(p, q) != 1 or p % q == 0:
            p = rng.randint(1, 9)
        x = Fraction(p, q) * rng.choice((-1, 1))
        a = rng.choice([v for v in range(2, 10) if v % q == 0])
    else:
        x = Fraction(rng.randint(-12, 12))
        while x == 0:
            x = Fraction(rng.randint(-12, 12))
    b = rng.choice([*range(-9, 0), *range(1, 10)])
    d = rng.choice([v for v in range(-20, 21) if v != 0])
    while x + b == 0:
        b = rng.choice([*range(-9, 0), *range(1, 10)])
    e_int = int(a * (x + b) + d)
    constant = a * b
    combined = constant + d
    answer = _solution_answer(x)
    prompt = f"Solve for x: {_distributed(a, b)} {_plus_term(d)} = {e_int}."
    distribute_step = (
        f"Distribute {a}: {_linear(a, constant)} {_plus_term(d)} = {e_int}."
    )
    combine_step = f"Combine the constants: {_linear(a, combined)} = {e_int}."
    if combined > 0:
        isolate = (
            f"Subtract {combined} from both sides: "
            f"{a}x = {e_int} - {combined} = {e_int - combined}."
        )
    elif combined < 0:
        isolate = (
            f"Add {-combined} to both sides: "
            f"{a}x = {e_int} + {-combined} = {e_int - combined}."
        )
    else:
        isolate = f"So {a}x = {e_int}."
    explanation = (
        f"{distribute_step} {combine_step} {isolate} "
        f"Divide both sides by {a}: x = {_grouped(a * x)} ÷ {a} = {_frac_text(x)}. "
        f"Check: {a}({_shifted_value(x, b)}) {_plus_term(d)} = {e_int}. So {answer}."
    )
    return _question(prompt, answer, explanation)


def _both_sides_standard(
    a: int,
    c: int,
    x: Fraction,
    b: int,
    d_int: int,
) -> dict[str, str]:
    diff = a - c
    answer = _solution_answer(x)
    prompt = f"Solve for x: {_linear(a, b)} = {_linear(c, d_int)}."
    isolate = (
        f"Subtract {b} from both sides: {_linear(diff, 0)} = {d_int} - {b} = {d_int - b}."
        if b > 0
        else f"Add {-b} to both sides: {_linear(diff, 0)} = {d_int} + {-b} = {d_int - b}."
    )
    divide = (
        ""
        if diff == 1
        else f"Divide both sides by {diff}: x = {_grouped(diff * x)} ÷ {diff} = {_frac_text(x)}. "
    )
    value = a * x + b
    explanation = (
        f"Subtract {_linear(c, 0)} from both sides: {_linear(diff, b)} = {d_int}. "
        f"{isolate} {divide}"
        f"Check: {_linear_check(a, b, x)} = {_linear_check(c, d_int, x)} = {_frac_text(value)}. "
        f"So {answer}."
    )
    return _question(prompt, answer, explanation)


def _both_sides(rng: random.Random, difficulty: str) -> dict[str, str]:
    if difficulty in ("easy", "medium"):
        a = rng.randint(2, 9)
        c = rng.randint(1, a - 1)
        if difficulty == "easy":
            x = Fraction(rng.randint(1, 12))
            b = rng.randint(1, 12)
        else:
            x = Fraction(rng.randint(-12, 12))
            while x == 0:
                x = Fraction(rng.randint(-12, 12))
            b = rng.choice([v for v in range(-20, 21) if v != 0])
        return _both_sides_standard(a, c, x, b, int((a - c) * x + b))

    if rng.random() < 0.5:
        while True:
            a = rng.randint(2, 9)
            c = rng.randint(1, a - 1)
            diff = a - c
            divisors = [q for q in (2, 3, 4) if diff % q == 0]
            if divisors:
                break
        q = rng.choice(divisors)
        p = rng.randint(1, 9)
        while math.gcd(p, q) != 1 or p % q == 0:
            p = rng.randint(1, 9)
        x = Fraction(p, q) * rng.choice((-1, 1))
        b = rng.choice([v for v in range(-20, 21) if v != 0])
        return _both_sides_standard(a, c, x, b, int(diff * x + b))

    a = rng.randint(2, 6)
    c = rng.randint(1, a - 1)
    b = rng.randint(1, 6)
    x = Fraction(rng.randint(-12, 12))
    while x == 0:
        x = Fraction(rng.randint(-12, 12))
    diff = a - c
    constant = a * b
    d_int = int(diff * x + constant)
    answer = _solution_answer(x)
    prompt = f"Solve for x: {_distributed(a, b)} = {_linear(c, d_int)}."
    isolate = (
        f"Subtract {constant} from both sides: "
        f"{_linear(diff, 0)} = {d_int} - {constant} = {d_int - constant}."
        if constant > 0
        else f"Add {-constant} to both sides: "
        f"{_linear(diff, 0)} = {d_int} + {-constant} = {d_int - constant}."
    )
    divide = (
        ""
        if diff == 1
        else f"Divide both sides by {diff}: x = {_grouped(diff * x)} ÷ {diff} = {_frac_text(x)}. "
    )
    value = a * (x + b)
    explanation = (
        f"Distribute {a} on the left: {_linear(a, constant)} = {_linear(c, d_int)}. "
        f"Subtract {_linear(c, 0)} from both sides: {_linear(diff, constant)} = {d_int}. "
        f"{isolate} {divide}"
        f"Check: {a}({_shifted_value(x, b)}) = {_linear_check(c, d_int, x)} = {_frac_text(value)}. "
        f"So {answer}."
    )
    return _question(prompt, answer, explanation)


def _quadratics(rng: random.Random, difficulty: str) -> dict[str, str]:
    if difficulty == "easy":
        roots = rng.sample(range(1, 10), 2)
    elif difficulty == "medium":
        roots = rng.sample([v for v in range(-9, 10) if v != 0], 2)
    else:
        roots = rng.sample([v for v in range(-15, 16) if v != 0], 2)
    roots.sort()
    r1, r2 = roots
    b = -(r1 + r2)
    c = r1 * r2
    answer = f"x = {r1} or x = {r2}"
    prompt = (
        f"Solve by factoring: {_quadratic_expr(b, c)} = 0. "
        "Give both values of x, separated by a comma."
    )
    explanation = (
        f"Find two numbers that multiply to {c} and add to {-b}. "
        f"Those numbers are {r1} and {r2}. "
        f"So the equation factors as {_factor_for_root(r1)}{_factor_for_root(r2)} = 0. "
        f"Solve each factor: {_factor_equation(r1)}; {_factor_equation(r2)}. "
        f"Check: {_quadratic_check(b, c, r1)}. "
        f"The solutions are {answer}."
    )
    return _question(prompt, answer, explanation)


_GENERATORS = {
    FAMILY_ARITHMETIC: _generate_arithmetic,
    FAMILY_PERCENTAGES: _generate_percentages,
    FAMILY_ONE_STEP: _one_step,
    FAMILY_TWO_STEP: _two_step,
    FAMILY_DISTRIBUTIVE: _distributive,
    FAMILY_BOTH_SIDES: _both_sides,
    FAMILY_QUADRATICS: _quadratics,
}


# ---------------------------------------------------------------------------
# Set generation
# ---------------------------------------------------------------------------


def _plan_families(rng: random.Random, family: str, count: int) -> list[str]:
    if family != MIXED:
        return [family] * count
    order = list(FAMILIES)
    rng.shuffle(order)
    return [order[index % len(order)] for index in range(count)]


def _plan_difficulties(rng: random.Random, difficulty: str, count: int) -> list[str]:
    if difficulty != MIXED:
        return [difficulty] * count
    start = rng.randrange(len(DIFFICULTIES))
    return [DIFFICULTIES[(start + index) % len(DIFFICULTIES)] for index in range(count)]


def _resolve_seed(seed: Any) -> int:
    if seed is None:
        return secrets.randbits(63)
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise MathPracticeError(
            f"Seed must be a whole number between 0 and {_MAX_SEED}."
        )
    if seed < 0 or seed > _MAX_SEED:
        raise MathPracticeError(
            f"Seed must be a whole number between 0 and {_MAX_SEED}."
        )
    return seed


def generate_math_quiz(
    *,
    family: Any = MIXED,
    count: Any = DEFAULT_QUESTIONS,
    difficulty: Any = "medium",
    seed: Any = None,
) -> dict[str, Any]:
    """Build a deterministic local math drill set.

    Same ``family``, ``count``, ``difficulty`` and ``seed`` always produce the
    same questions. With ``seed=None`` a random seed is chosen and returned so
    the set can be reproduced later.
    """
    family_key = normalize_family(family)
    difficulty_key = normalize_difficulty(difficulty)
    if isinstance(count, bool) or not isinstance(count, int):
        raise MathPracticeError("Question count must be a whole number.")
    if count < 1 or count > MAX_QUESTIONS:
        raise MathPracticeError(f"Choose between 1 and {MAX_QUESTIONS} questions.")
    resolved_seed = _resolve_seed(seed)
    rng = random.Random(resolved_seed)

    families = _plan_families(rng, family_key, count)
    difficulties = _plan_difficulties(rng, difficulty_key, count)
    questions: list[dict[str, Any]] = []
    seen_prompts: set[str] = set()
    for index, (question_family, level) in enumerate(
        zip(families, difficulties), start=1
    ):
        generator = _GENERATORS[question_family]
        candidate: dict[str, str] | None = None
        for _ in range(64):
            generated = generator(rng, level)
            if generated["question"] not in seen_prompts:
                candidate = generated
                break
        if candidate is None:  # pragma: no cover - only for very tiny drill spaces
            candidate = generator(rng, level)
        seen_prompts.add(candidate["question"])
        questions.append(
            {
                "question_id": f"q_{index}",
                "question_type": "short_answer",
                "question": candidate["question"],
                "correct_answer": candidate["correct_answer"],
                "explanation": candidate["explanation"],
                "difficulty": level,
                "answer_check": ANSWER_CHECK,
            }
        )

    label = FAMILY_LABELS[family_key]
    return {
        "family": family_key,
        "family_label": label,
        "difficulty": difficulty_key,
        "seed": resolved_seed,
        "count": count,
        "title": f"Local math drills: {label}",
        "topic": (
            f"Offline math practice — {label}, {difficulty_key} difficulty. "
            "Generated on this device with no model calls."
        ),
        "notice": (
            f"Deterministic local drill set · seed {resolved_seed} · "
            "no AI or network calls. Reuse this seed with the same family, "
            "count, and difficulty to reproduce these questions."
        ),
        "types": ["short_answer"],
        "questions": questions,
    }


# ---------------------------------------------------------------------------
# Answer normalizer / checker
# ---------------------------------------------------------------------------

_SPLIT_ANSWERS = re.compile(r"\s*(?:,|;|\bor\b|\band\b)\s*", re.IGNORECASE)
_ASSIGNMENT = re.compile(r"^([A-Za-z])\s*=")
_FRACTION_TOKEN = re.compile(r"^([+-]?\d+)\s*/\s*([+-]?\d+)$")
_DECIMAL_TOKEN = re.compile(r"^[+-]?(?:\d+(?:\.\d*)?|\.\d+)$")
_TRAILING_PUNCTUATION = " .!?"


def _clean_math_text(value: Any) -> str:
    text = unicodedata.normalize("NFKC", str(value if value is not None else ""))
    for dash in ("\u2212", "\u2013", "\u2014"):
        text = text.replace(dash, "-")
    text = text.strip().strip("$").strip()
    return text.rstrip(".!?").strip()


def _split_answers(text: str) -> list[str]:
    return [part.strip() for part in _SPLIT_ANSWERS.split(text) if part.strip()]


def _trim_part(text: str) -> str:
    return text.strip().rstrip(_TRAILING_PUNCTUATION).strip()


def _assignment_variable(parts: list[str]) -> str:
    for part in parts:
        match = _ASSIGNMENT.match(part)
        if match:
            return match.group(1)
    return ""


def _strip_assignment(part: str, variable: str) -> str:
    if not variable:
        return part
    match = re.match(
        rf"^(?:{re.escape(variable)}\s*=\s*|=)\s*", part, flags=re.IGNORECASE
    )
    if match:
        return part[match.end() :].strip()
    return part


def parse_math_value(value: Any) -> Fraction | None:
    """Parse an integer, decimal, or ``a/b`` fraction exactly; ``None`` if invalid."""
    text = _trim_part(_clean_math_text(value))
    if not text:
        return None
    fraction = _FRACTION_TOKEN.match(text)
    if fraction:
        numerator = int(fraction.group(1))
        denominator = int(fraction.group(2))
        if denominator == 0:
            return None
        return Fraction(numerator, denominator)
    if _DECIMAL_TOKEN.match(text):
        try:
            return Fraction(Decimal(text))
        except (InvalidOperation, ValueError):
            return None
    return None


def normalize_math_value(value: Any) -> str | None:
    """Canonical reduced form of a numeric answer (``"0.75"`` -> ``"3/4"``)."""
    parsed = parse_math_value(value)
    if parsed is None:
        return None
    return _frac_text(parsed)


def check_math_answer(expected: Any, given: Any) -> bool:
    """Compare two math answers exactly, accepting common equivalent forms.

    Accepted equivalences (all without evaluating arbitrary expressions):
    - integers, decimals, and fractions: ``3``, ``3.0``, ``6/2``, ``3/1``;
    - ``x = 3`` / ``x = 3/4`` against ``3`` / ``3/4`` / ``0.75``;
    - multiple solutions in any order: ``x = 2 or x = 3`` against ``3, 2``;
    - percentages: ``25%`` against ``25`` or ``25%``.

    Anything unparseable, empty, or with a different value returns ``False``.
    The function never raises on arbitrary input.
    """
    expected_text = _clean_math_text(expected)
    given_text = _clean_math_text(given)
    if not expected_text or not given_text:
        return False

    percent = expected_text.endswith("%")
    if percent:
        expected_text = expected_text[:-1].strip()

    expected_raw = _split_answers(expected_text)
    if not expected_raw:
        return False
    variable = _assignment_variable(expected_raw)
    expected_values: list[Fraction] = []
    for part in expected_raw:
        cleaned = _trim_part(part)
        if percent and cleaned.endswith("%"):
            cleaned = cleaned[:-1].strip()
        cleaned = _strip_assignment(cleaned, variable)
        value = parse_math_value(cleaned)
        if value is None:
            return False
        expected_values.append(value)

    given_raw = _split_answers(given_text)
    if not given_raw:
        return False
    given_values: list[Fraction] = []
    for part in given_raw:
        cleaned = _trim_part(part)
        if percent and cleaned.endswith("%"):
            cleaned = cleaned[:-1].strip()
        cleaned = _strip_assignment(cleaned, variable)
        value = parse_math_value(cleaned)
        if value is None:
            return False
        given_values.append(value)

    if len(expected_values) != len(given_values):
        return False
    return sorted(expected_values) == sorted(given_values)


__all__ = [
    "ANSWER_CHECK",
    "DEFAULT_QUESTIONS",
    "DIFFICULTIES",
    "FAMILIES",
    "FAMILY_LABELS",
    "MATH_DIFFICULTIES",
    "MAX_QUESTIONS",
    "MIXED",
    "MathPracticeError",
    "check_math_answer",
    "generate_math_quiz",
    "normalize_difficulty",
    "normalize_family",
    "normalize_math_value",
    "parse_math_value",
]
