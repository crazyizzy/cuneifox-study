"""Deterministic local tools for Cuneifox Core.

Every matcher is deliberately strict: it answers only an unambiguous
calculator expression, local date/time question or explicit unit conversion.
Anything else returns ``None`` so the normal tutor path keeps the turn.
Nothing here imports an LLM or uses ``eval``.
"""

from __future__ import annotations

import ast
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
import math
import re
from typing import Any

from .constants import LOCAL_TOOL_IDS
from .settings import get_settings

_MAX_EXPRESSION_CHARS = 240
_MAX_AST_NODES = 80
_MAX_EXPONENT = 1000
_MAX_INT_BITS = 400
_MAX_FLOAT_ABS = 1e100


class ToolInputError(ValueError):
    """Raised when explicit input does not match a local tool's grammar."""


@dataclass(frozen=True, slots=True)
class LocalToolResult:
    """A fully computed local answer (no model calls were made)."""

    tool_id: str
    name: str
    input: str
    output: str
    data: dict[str, Any]


@dataclass(frozen=True, slots=True)
class LocalTool:
    id: str
    name: str
    description: str
    examples: tuple[str, ...]
    category: str
    safety: str
    matcher: Callable[[str], LocalToolResult | None]


class _CalculationError(ValueError):
    """Internal signal that an expression is unsafe, malformed or overflowing."""


# ---------------------------------------------------------------------------
# Shared text helpers
# ---------------------------------------------------------------------------

_QUESTION_MARKER_RE = re.compile(r"\[User Question\]\s*")
_WHITESPACE_RE = re.compile(r"\s+")
_POLITE_PREFIX_RE = re.compile(
    r"^(?:"
    r"hey\s+cuneifox|hi\s+cuneifox|please|"
    r"can\s+you|could\s+you|would\s+you|tell\s+me|"
    r"what(?:'s|\s+is|\s+are)|whats|"
    r"how\s+much\s+is|how\s+much\s+are|"
    r"calculate|compute|evaluate|work\s+out|"
    r"convert|change|solve"
    r")\b[\s:,=\-]*",
    re.IGNORECASE,
)
_DATE_LIKE_RE = re.compile(
    r"\b\d{4}[-/]\d{1,2}[-/]\d{1,2}\b|\b\d{1,2}/\d{1,2}/\d{2,4}\b|\b\d{1,2}:\d{2}\b"
)
_URL_LIKE_RE = re.compile(r"https?://|www\.", re.IGNORECASE)


def _strip_question_marker(text: str) -> str:
    value = (text or "").replace("’", "'").replace("‘", "'").strip()
    markers = list(_QUESTION_MARKER_RE.finditer(value))
    if markers:
        value = value[markers[-1].end() :]
    return value.strip()


def _strip_polite_prefix(text: str) -> str:
    value = _WHITESPACE_RE.sub(" ", text).strip()
    value = re.sub(r"[\s,]*please$", "", value, flags=re.IGNORECASE).strip()
    for _ in range(4):
        updated = _POLITE_PREFIX_RE.sub("", value, count=1).strip()
        if updated == value or not updated:
            break
        value = updated
    return value


def _format_number(value: int | float, *, significant: int = 12) -> str:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise _CalculationError("unsupported value")
    if isinstance(value, int):
        return str(value)
    if not math.isfinite(value):
        raise _CalculationError("result is not finite")
    if value == 0:
        return "0"
    rounded = round(value)
    if abs(value - rounded) <= 1e-12 * max(1.0, abs(value)) and abs(rounded) < 1e15:
        return str(int(rounded))
    text = f"{value:.{significant}g}"
    if ("e" in text or "E" in text) and 1e-6 <= abs(value) < 1e15:
        decimals = max(0, significant - 1 - int(math.floor(math.log10(abs(value)))))
        fixed = f"{value:.{min(decimals, 12)}f}"
        if "." in fixed:
            fixed = fixed.rstrip("0").rstrip(".")
        text = fixed
    return text


# ---------------------------------------------------------------------------
# Calculator: whitelisted AST evaluator, never eval()
# ---------------------------------------------------------------------------

_UNICODE_OPS = str.maketrans(
    {
        "×": "*",
        "✕": "*",
        "·": "*",
        "÷": "/",
        "−": "-",
        "–": "-",
        "—": "-",
        "＋": "+",
        "（": "(",
        "）": ")",
    }
)
_THOUSANDS_RE = re.compile(r"(?<=\d),(?=\d)")
_PCT_OF_RE = re.compile(
    r"^(?P<left>[+-]?(?:\d+(?:\.\d*)?|\.\d+))\s*(?:%|percent)\s+of\s+"
    r"(?P<right>[+-]?(?:\d+(?:\.\d*)?|\.\d+))$",
    re.IGNORECASE,
)
_WHAT_PERCENT_RE = re.compile(
    r"^what\s+percent(?:age)?\s+of\s+(?P<whole>[+-]?(?:\d+(?:\.\d*)?|\.\d+))\s+is\s+"
    r"(?P<part>[+-]?(?:\d+(?:\.\d*)?|\.\d+))$",
    re.IGNORECASE,
)
_PERCENT_IS_RE = re.compile(
    r"^(?P<part>[+-]?(?:\d+(?:\.\d*)?|\.\d+))\s+is\s+what\s+percent(?:age)?\s+of\s+"
    r"(?P<whole>[+-]?(?:\d+(?:\.\d*)?|\.\d+))$",
    re.IGNORECASE,
)
_ALLOWED_FUNCTIONS = {"sqrt", "pow", "abs", "round"}
_FUNCTION_NAME_RE = re.compile(r"\b(?:sqrt|pow|abs|round)\b")
_ALLOWED_EXPR_CHARS_RE = re.compile(r"^[0-9\s+\-*/^().%,]+$")
_BINARY_OP_RE = re.compile(r"(?:\d|\))\s*(?:\*\*|[+\-*/%])\s*[+\-]?(?:\d|\(|\.)")


def _check_number(value: Any) -> int | float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise _CalculationError("unsupported result")
    if isinstance(value, float):
        if not math.isfinite(value) or abs(value) > _MAX_FLOAT_ABS:
            raise _CalculationError("result is too large")
    elif abs(value).bit_length() > _MAX_INT_BITS:
        raise _CalculationError("result is too large")
    return value


def _safe_pow(base: int | float, exponent: int | float) -> int | float:
    if isinstance(exponent, float):
        if not math.isfinite(exponent) or abs(exponent) > _MAX_EXPONENT:
            raise _CalculationError("exponent is too large")
    elif abs(exponent) > _MAX_EXPONENT:
        raise _CalculationError("exponent is too large")
    if base == 0 and exponent < 0:
        raise _CalculationError("division by zero")
    if base < 0 and not float(exponent).is_integer():
        raise _CalculationError("fractional power of a negative number")
    try:
        return _check_number(base**exponent)
    except (OverflowError, ZeroDivisionError, ValueError) as exc:
        raise _CalculationError("power could not be evaluated") from exc


def _eval_node(node: ast.AST) -> int | float:
    if isinstance(node, ast.Expression):
        return _eval_node(node.body)
    if isinstance(node, ast.Constant):
        if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
            raise _CalculationError("only numeric literals are allowed")
        return _check_number(node.value)
    if isinstance(node, ast.UnaryOp):
        if not isinstance(node.op, (ast.UAdd, ast.USub)):
            raise _CalculationError("unsupported unary operator")
        operand = _eval_node(node.operand)
        return operand if isinstance(node.op, ast.UAdd) else _check_number(-operand)
    if isinstance(node, ast.BinOp):
        left = _eval_node(node.left)
        right = _eval_node(node.right)
        try:
            if isinstance(node.op, ast.Add):
                result = left + right
            elif isinstance(node.op, ast.Sub):
                result = left - right
            elif isinstance(node.op, ast.Mult):
                result = left * right
            elif isinstance(node.op, ast.Div):
                result = left / right
            elif isinstance(node.op, ast.FloorDiv):
                result = left // right
            elif isinstance(node.op, ast.Mod):
                result = left % right
            elif isinstance(node.op, ast.Pow):
                result = _safe_pow(left, right)
            else:
                raise _CalculationError("unsupported operator")
        except (ZeroDivisionError, OverflowError, ValueError) as exc:
            raise _CalculationError("expression could not be evaluated") from exc
        return _check_number(result)
    if isinstance(node, ast.Call):
        if not isinstance(node.func, ast.Name) or node.func.id not in _ALLOWED_FUNCTIONS:
            raise _CalculationError("unsupported function")
        if node.keywords or any(isinstance(arg, ast.Starred) for arg in node.args):
            raise _CalculationError("unsupported call syntax")
        name = node.func.id
        args = [_eval_node(arg) for arg in node.args]
        if name == "sqrt":
            if len(args) != 1 or args[0] < 0:
                raise _CalculationError("sqrt needs one non-negative argument")
            return _check_number(math.sqrt(args[0]))
        if name == "pow":
            if len(args) != 2:
                raise _CalculationError("pow needs two arguments")
            return _safe_pow(args[0], args[1])
        if name == "abs":
            if len(args) != 1:
                raise _CalculationError("abs needs one argument")
            return _check_number(abs(args[0]))
        if name == "round":
            if len(args) != 1:
                raise _CalculationError("round needs one argument")
            return _check_number(round(args[0]))
        raise _CalculationError("unsupported function")
    raise _CalculationError("unsupported expression")


def _safe_evaluate(expression: str) -> int | float:
    if len(expression) > _MAX_EXPRESSION_CHARS:
        raise _CalculationError("expression is too long")
    try:
        tree = ast.parse(expression, mode="eval")
    except (SyntaxError, ValueError, RecursionError, MemoryError) as exc:
        raise _CalculationError("expression is not valid arithmetic") from exc
    if sum(1 for _ in ast.walk(tree)) > _MAX_AST_NODES:
        raise _CalculationError("expression is too complex")
    try:
        return _eval_node(tree)
    except RecursionError as exc:
        raise _CalculationError("expression is too deeply nested") from exc
    except (OverflowError, MemoryError) as exc:
        raise _CalculationError("expression could not be evaluated") from exc


def _normalize_math(text: str) -> str:
    value = text.translate(_UNICODE_OPS)
    value = _THOUSANDS_RE.sub("", value)
    value = value.replace("^", "**")
    return _WHITESPACE_RE.sub(" ", value).strip()


def _calculator_result(expression: str, value: int | float) -> LocalToolResult:
    formatted = _format_number(value)
    return LocalToolResult(
        tool_id="calculator",
        name="Local Calculator",
        input=expression,
        output=f"{expression} = {formatted}",
        data={
            "expression": expression,
            "result": formatted,
            "value": value,
            "percent": "%" in expression,
        },
    )


def _match_calculator(text: str) -> LocalToolResult | None:
    raw = _strip_question_marker(text)
    if not raw or len(raw) > _MAX_EXPRESSION_CHARS + 40:
        return None
    if "\n" in raw or "```" in raw or _DATE_LIKE_RE.search(raw) or _URL_LIKE_RE.search(raw):
        return None
    cleaned = _strip_polite_prefix(raw)
    cleaned = cleaned.strip().strip("`\"'").strip()
    cleaned = re.sub(r"[\s?=.!]+$", "", cleaned).strip()
    if not cleaned or len(cleaned) > _MAX_EXPRESSION_CHARS:
        return None
    normalized_commas = _THOUSANDS_RE.sub("", cleaned)

    try:
        percent_of = _PCT_OF_RE.match(normalized_commas)
        if percent_of:
            left = float(percent_of.group("left"))
            right = float(percent_of.group("right"))
            value = _check_number(left / 100 * right)
            return _calculator_result(cleaned, value)
        what_percent = _WHAT_PERCENT_RE.match(normalized_commas)
        if what_percent:
            whole = float(what_percent.group("whole"))
            part = float(what_percent.group("part"))
            if whole == 0:
                return None
            value = _check_number(part / whole * 100)
            formatted = _format_number(value)
            return LocalToolResult(
                tool_id="calculator",
                name="Local Calculator",
                input=cleaned,
                output=(
                    f"{what_percent.group('part')} is {formatted}% "
                    f"of {what_percent.group('whole')}"
                ),
                data={
                    "expression": cleaned,
                    "result": f"{formatted}%",
                    "value": value,
                    "percent": True,
                },
            )
        percent_is = _PERCENT_IS_RE.match(normalized_commas)
        if percent_is:
            whole = float(percent_is.group("whole"))
            part = float(percent_is.group("part"))
            if whole == 0:
                return None
            value = _check_number(part / whole * 100)
            formatted = _format_number(value)
            return LocalToolResult(
                tool_id="calculator",
                name="Local Calculator",
                input=cleaned,
                output=f"{percent_is.group('part')} is {formatted}% of {percent_is.group('whole')}",
                data={
                    "expression": cleaned,
                    "result": f"{formatted}%",
                    "value": value,
                    "percent": True,
                },
            )
    except (ValueError, _CalculationError):
        return None

    expression = _normalize_math(cleaned)
    without_functions = _FUNCTION_NAME_RE.sub("", expression)
    if re.search(r"[a-z_]", without_functions):
        return None
    if not _ALLOWED_EXPR_CHARS_RE.match(without_functions):
        return None
    if not (_BINARY_OP_RE.search(expression) or _FUNCTION_NAME_RE.search(expression)):
        return None
    try:
        value = _safe_evaluate(expression)
    except _CalculationError:
        return None
    return _calculator_result(cleaned, value)


# ---------------------------------------------------------------------------
# Clock: local date, time and weekday
# ---------------------------------------------------------------------------

_TIME_PHRASES = frozenset(
    {
        "the time",
        "time now",
        "current time",
        "what time is it",
        "what time is it now",
        "what time is it right now",
        "what time it is",
        "what is the time",
        "whats the time",
        "what is the time now",
        "whats the time now",
        "what is the current time",
        "whats the current time",
        "what is current time",
        "whats current time",
        "what is the local time",
        "whats the local time",
        "what is the local time now",
        "whats the local time now",
        "what time is it in my timezone",
        "what is the time in my timezone",
        "current time in my timezone",
    }
)
_DATE_PHRASES = frozenset(
    {
        "the date",
        "date now",
        "date today",
        "current date",
        "todays date",
        "what is the date",
        "whats the date",
        "what is the date now",
        "whats the date now",
        "what is the date today",
        "whats the date today",
        "what is the current date",
        "whats the current date",
        "what is current date",
        "whats current date",
        "what is todays date",
        "whats todays date",
        "what date is it",
        "what date is it today",
        "what date is today",
        "what is today",
        "whats today",
    }
)
_DAY_PHRASES = frozenset(
    {
        "what day is it",
        "what day is it today",
        "what day is it right now",
        "what day is today",
        "what is the day",
        "what is the day today",
        "what is todays day",
        "what day of the week is it",
        "what day of the week is today",
        "what weekday is it",
        "what is the weekday",
        "which day is it",
        "which day is today",
    }
)
_DATETIME_PHRASES = frozenset(
    {
        "date and time",
        "current date and time",
        "what is the date and time",
        "whats the date and time",
        "what is the current date and time",
        "whats the current date and time",
        "what is todays date and time",
        "whats todays date and time",
        "what time and date is it",
        "what is the time and date",
        "whats the time and date",
    }
)
_CLOCK_LEAD_RE = re.compile(
    r"^(?:(?:hey|hi)\s+(?:cuneifox|cuneifox)[,\s]+|"
    r"please\s+|(?:can|could|would)\s+you\s+(?:please\s+)?|tell\s+me\s+)",
    re.IGNORECASE,
)


def _local_now() -> datetime:
    """Current time in the device's local time zone (patchable in tests)."""

    return datetime.now().astimezone()


def _normalize_clock_query(text: str) -> str:
    value = _strip_question_marker(text)
    if not value or len(value) > 140:
        return ""
    value = value.lower().replace("’", "'").replace("‘", "'").replace("`", "'")
    for _ in range(3):
        updated = _CLOCK_LEAD_RE.sub("", value, count=1).strip()
        if updated == value or not updated:
            break
        value = updated
    value = value.replace("what's", "whats").replace("today's", "todays").replace("it's", "its")
    value = re.sub(r"[?!.,;:]+", " ", value)
    return _WHITESPACE_RE.sub(" ", value).strip()


def _clock_kind(text: str) -> str:
    value = _normalize_clock_query(text)
    if not value:
        return ""
    if value in _DATETIME_PHRASES:
        return "datetime"
    if value in _TIME_PHRASES:
        return "time"
    if value in _DATE_PHRASES:
        return "date"
    if value in _DAY_PHRASES:
        return "day"
    return ""


def _match_clock(text: str) -> LocalToolResult | None:
    kind = _clock_kind(text)
    if not kind:
        return None
    now = _local_now()
    timezone_name = (
        now.tzname()
        or (str(now.tzinfo) if now.tzinfo is not None else "")
        or "local time"
    )
    weekday = now.strftime("%A")
    date_text = f"{weekday}, {now.day} {now.strftime('%B')} {now.year}"
    time_text = now.strftime("%H:%M")
    if kind == "time":
        output = f"It is {time_text} ({timezone_name})."
    elif kind == "date":
        output = f"Today is {date_text}."
    elif kind == "day":
        output = f"Today is {weekday}."
    else:
        output = f"It is {date_text}, {time_text} ({timezone_name})."
    return LocalToolResult(
        tool_id="clock",
        name="Local Clock",
        input=_strip_question_marker(text).strip(),
        output=output,
        data={
            "kind": kind,
            "date": now.date().isoformat(),
            "time": time_text,
            "weekday": weekday,
            "timezone": timezone_name,
            "iso": now.isoformat(timespec="seconds"),
        },
    )


# ---------------------------------------------------------------------------
# Unit converter: common length, mass, temperature and time units
# ---------------------------------------------------------------------------

_UNIT_FACTORS: dict[str, dict[str, float]] = {
    "length": {
        "mm": 0.001,
        "cm": 0.01,
        "m": 1.0,
        "km": 1000.0,
        "in": 0.0254,
        "ft": 0.3048,
        "yd": 0.9144,
        "mi": 1609.344,
    },
    "mass": {
        "mg": 1e-6,
        "g": 1e-3,
        "kg": 1.0,
        "t": 1000.0,
        "oz": 0.028349523125,
        "lb": 0.45359237,
    },
    "time": {
        "s": 1.0,
        "min": 60.0,
        "h": 3600.0,
        "day": 86400.0,
        "week": 604800.0,
    },
    "temperature": {"c": 1.0, "f": 1.0, "k": 1.0},
}
_UNIT_CATEGORY_ORDER = ("length", "mass", "time", "temperature")
_UNIT_ALIASES: dict[str, dict[str, str]] = {
    "length": {
        "mm": "mm",
        "millimeter": "mm",
        "millimeters": "mm",
        "millimetre": "mm",
        "millimetres": "mm",
        "cm": "cm",
        "centimeter": "cm",
        "centimeters": "cm",
        "centimetre": "cm",
        "centimetres": "cm",
        "m": "m",
        "meter": "m",
        "meters": "m",
        "metre": "m",
        "metres": "m",
        "km": "km",
        "kilometer": "km",
        "kilometers": "km",
        "kilometre": "km",
        "kilometres": "km",
        "in": "in",
        "inch": "in",
        "inches": "in",
        "ft": "ft",
        "foot": "ft",
        "feet": "ft",
        "yd": "yd",
        "yard": "yd",
        "yards": "yd",
        "mi": "mi",
        "mile": "mi",
        "miles": "mi",
    },
    "mass": {
        "mg": "mg",
        "milligram": "mg",
        "milligrams": "mg",
        "milligramme": "mg",
        "milligrammes": "mg",
        "g": "g",
        "gram": "g",
        "grams": "g",
        "gramme": "g",
        "grammes": "g",
        "kg": "kg",
        "kilogram": "kg",
        "kilograms": "kg",
        "kilogramme": "kg",
        "kilogrammes": "kg",
        "t": "t",
        "tonne": "t",
        "tonnes": "t",
        "metric ton": "t",
        "metric tons": "t",
        "oz": "oz",
        "ounce": "oz",
        "ounces": "oz",
        "lb": "lb",
        "lbs": "lb",
        "pound": "lb",
        "pounds": "lb",
    },
    "time": {
        "s": "s",
        "sec": "s",
        "secs": "s",
        "second": "s",
        "seconds": "s",
        "min": "min",
        "mins": "min",
        "minute": "min",
        "minutes": "min",
        "h": "h",
        "hr": "h",
        "hrs": "h",
        "hour": "h",
        "hours": "h",
        "day": "day",
        "days": "day",
        "week": "week",
        "weeks": "week",
        "wk": "week",
        "wks": "week",
    },
    "temperature": {
        "c": "c",
        "celsius": "c",
        "centigrade": "c",
        "f": "f",
        "fahrenheit": "f",
        "k": "k",
        "kelvin": "k",
    },
}
_UNIT_SYMBOLS: dict[str, dict[str, str]] = {
    "length": {
        "mm": "mm",
        "cm": "cm",
        "m": "m",
        "km": "km",
        "in": "in",
        "ft": "ft",
        "yd": "yd",
        "mi": "mi",
    },
    "mass": {"mg": "mg", "g": "g", "kg": "kg", "t": "t", "oz": "oz", "lb": "lb"},
    "time": {"s": "s", "min": "min", "h": "h", "day": "day", "week": "week"},
    "temperature": {"c": "°C", "f": "°F", "k": "K"},
}
_NUMBER_PATTERN = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?"
_UNIT_PATTERN = r"[a-z]+"
_UNIT_TO_RE = re.compile(
    rf"^(?P<value>{_NUMBER_PATTERN})\s*(?P<from>{_UNIT_PATTERN})\s*"
    rf"(?:to|into|in|as|=|->|→)\s*(?P<to>{_UNIT_PATTERN})$",
    re.IGNORECASE,
)
_HOW_MANY_RE = re.compile(
    rf"^how\s+many\s+(?P<to>{_UNIT_PATTERN})\s+(?:are\s+)?(?:there\s+)?in\s+"
    rf"(?P<value>{_NUMBER_PATTERN})\s*(?P<from>{_UNIT_PATTERN})$",
    re.IGNORECASE,
)
_DEGREE_PHRASE_RE = re.compile(
    r"\b(?:degrees?|deg\.?)\s*(celsius|centigrade|fahrenheit|kelvin|c|f|k)\b",
    re.IGNORECASE,
)
_METRIC_TON_RE = re.compile(r"\b(?:metric\s+tons?|tonnes?)\b", re.IGNORECASE)


def _normalize_unit_text(text: str) -> str:
    value = text.lower().replace("º", "°").replace("˚", "°")
    value = _DEGREE_PHRASE_RE.sub(
        lambda match: {
            "celsius": "c",
            "centigrade": "c",
            "fahrenheit": "f",
            "kelvin": "k",
            "c": "c",
            "f": "f",
            "k": "k",
        }[match.group(1).lower()],
        value,
    )
    value = _METRIC_TON_RE.sub("t", value)
    value = value.replace("°c", "c").replace("℃", "c")
    value = value.replace("°f", "f").replace("℉", "f")
    value = value.replace("°k", "k")
    return _WHITESPACE_RE.sub(" ", value).strip()


def _resolve_units(from_token: str, to_token: str) -> tuple[str, str, str] | None:
    found: list[tuple[str, str, str]] = []
    for category in _UNIT_CATEGORY_ORDER:
        aliases = _UNIT_ALIASES[category]
        from_unit = aliases.get(from_token)
        to_unit = aliases.get(to_token)
        if from_unit and to_unit:
            found.append((category, from_unit, to_unit))
    return found[0] if len(found) == 1 else None


def _to_kelvin(value: float, unit: str) -> float:
    if unit == "c":
        return value + 273.15
    if unit == "f":
        return (value - 32.0) * 5.0 / 9.0 + 273.15
    return value


def _from_kelvin(value: float, unit: str) -> float:
    if unit == "c":
        return value - 273.15
    if unit == "f":
        return (value - 273.15) * 9.0 / 5.0 + 32.0
    return value


def _convert_units(
    value: float, category: str, from_unit: str, to_unit: str
) -> float:
    if category == "temperature":
        return _from_kelvin(_to_kelvin(value, from_unit), to_unit)
    factors = _UNIT_FACTORS[category]
    return value * factors[from_unit] / factors[to_unit]


def _match_unit_converter(text: str) -> LocalToolResult | None:
    raw = _strip_question_marker(text)
    if not raw or len(raw) > 180 or "\n" in raw or "```" in raw or _URL_LIKE_RE.search(raw):
        return None
    cleaned = _strip_polite_prefix(raw)
    cleaned = cleaned.strip().strip("`\"'").strip()
    cleaned = re.sub(r"[\s?=!]+$", "", cleaned).strip()
    cleaned = _THOUSANDS_RE.sub("", cleaned)
    if not cleaned:
        return None
    normalized = _normalize_unit_text(cleaned)
    match = _UNIT_TO_RE.match(normalized) or _HOW_MANY_RE.match(normalized)
    if not match:
        return None
    try:
        value = float(match.group("value"))
    except ValueError:
        return None
    if not math.isfinite(value):
        return None
    resolved = _resolve_units(match.group("from").lower(), match.group("to").lower())
    if resolved is None:
        return None
    category, from_unit, to_unit = resolved
    try:
        converted = _convert_units(value, category, from_unit, to_unit)
        if not math.isfinite(converted):
            return None
        result_text = _format_number(converted, significant=6)
    except (_CalculationError, ValueError, OverflowError):
        return None
    input_symbol = _UNIT_SYMBOLS[category][from_unit]
    output_symbol = _UNIT_SYMBOLS[category][to_unit]
    output = (
        f"{_format_number(value, significant=10)} {input_symbol} = "
        f"{result_text} {output_symbol}"
    )
    return LocalToolResult(
        tool_id="unit_converter",
        name="Unit Converter",
        input=_strip_question_marker(text).strip(),
        output=output,
        data={
            "category": category,
            "from_value": value,
            "from_unit": input_symbol,
            "to_value": converted,
            "to_unit": output_symbol,
        },
    )


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------

_TOOLS: tuple[LocalTool, ...] = (
    LocalTool(
        id="calculator",
        name="Local Calculator",
        description=(
            "Evaluates arithmetic, percentages, square roots and powers with a "
            "safe parser. Runs on this device — no AI call."
        ),
        examples=("12 + 7 * 3", "what is 15% of 80", "sqrt(144)", "2^10"),
        category="math",
        safety="Whitelisted AST evaluator; no eval, attribute access or code execution.",
        matcher=_match_calculator,
    ),
    LocalTool(
        id="clock",
        name="Local Clock",
        description=(
            "Tells today's date, the current time and the weekday using the "
            "device's local time zone. No AI call."
        ),
        examples=("What time is it?", "What is today's date?", "What day is today?"),
        category="time",
        safety="Reads the local system clock only; no network or model call.",
        matcher=_match_clock,
    ),
    LocalTool(
        id="unit_converter",
        name="Unit Converter",
        description=(
            "Converts common lengths, masses, temperatures and durations "
            "locally with explicit unit names. No AI call."
        ),
        examples=(
            "5 km to miles",
            "convert 100 F to C",
            "2 hours in minutes",
            "how many grams in 2 kg",
        ),
        category="units",
        safety="Fixed local conversion tables; no network or model call.",
        matcher=_match_unit_converter,
    ),
)
_TOOLS_BY_ID: dict[str, LocalTool] = {tool.id: tool for tool in _TOOLS}


def get_tool(tool_id: str) -> LocalTool | None:
    return _TOOLS_BY_ID.get(tool_id)


def list_tools() -> list[dict[str, Any]]:
    """Return descriptor metadata plus the persisted enabled state."""

    try:
        enabled = get_settings()["tools"]
    except Exception:
        enabled = {}
    return [
        {
            "id": tool.id,
            "name": tool.name,
            "description": tool.description,
            "examples": list(tool.examples),
            "enabled": bool(enabled.get(tool.id, True)),
            "local": True,
            "category": tool.category,
            "safety": tool.safety,
            "ai_calls": 0,
        }
        for tool in _TOOLS
    ]


def run_tool(tool_id: str, text: str) -> LocalToolResult:
    """Explicitly invoke a local tool; raises on unknown tool or unmatchable input."""

    tool = get_tool(tool_id)
    if tool is None:
        raise KeyError(tool_id)
    result = tool.matcher(text or "")
    if result is None:
        raise ToolInputError(
            f"That doesn't look like an unambiguous {tool.name} request."
        )
    return result


def match_tool(text: str) -> LocalToolResult | None:
    """Match a message against every local tool (ignoring enabled state)."""

    for tool in _TOOLS:
        try:
            result = tool.matcher(text or "")
        except Exception:  # a matcher must never break a chat turn
            result = None
        if result is not None:
            return result
    return None


def match_enabled_tool(text: str) -> LocalToolResult | None:
    """Match a message against the locally enabled tools only."""

    try:
        enabled = get_settings()["tools"]
    except Exception:
        enabled = {}
    for tool in _TOOLS:
        if not bool(enabled.get(tool.id, True)):
            continue
        try:
            result = tool.matcher(text or "")
        except Exception:
            result = None
        if result is not None:
            return result
    return None


__all__ = [
    "LOCAL_TOOL_IDS",
    "LocalTool",
    "LocalToolResult",
    "ToolInputError",
    "get_tool",
    "list_tools",
    "match_enabled_tool",
    "match_tool",
    "run_tool",
]
