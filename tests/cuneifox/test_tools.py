"""Deterministic local tools: safe calculator, local clock and unit conversion."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from cuneifox.local import tools


def test_calculator_evaluates_arithmetic_percentages_roots_and_powers() -> None:
    assert tools.run_tool("calculator", "12 + 7 * 3").output == "12 + 7 * 3 = 33"
    assert tools.run_tool("calculator", "what is 15% of 80?").output == "15% of 80 = 12"
    assert tools.run_tool("calculator", "sqrt(144)").output == "sqrt(144) = 12"
    assert tools.run_tool("calculator", "2^10").output == "2^10 = 1024"
    assert tools.run_tool("calculator", "what is 0.1 + 0.2").output == "0.1 + 0.2 = 0.3"
    assert (
        tools.run_tool("calculator", "what percent of 80 is 20").output
        == "20 is 25% of 80"
    )
    assert (
        tools.run_tool("calculator", "40 is what percentage of 200").output
        == "40 is 20% of 200"
    )
    assert tools.run_tool("calculator", "pow(2, 8)").output == "pow(2, 8) = 256"


@pytest.mark.parametrize(
    "message",
    [
        "__import__('os').system('echo hi')",
        "open('/etc/passwd').read()",
        "(1).__class__",
        "2**100000",
        "9**1000",
        "9" * 300 + " + 1",
        "What is 1/0",
        "sqrt(-1)",
    ],
)
def test_calculator_rejects_unsafe_oversized_or_undefined_input(message: str) -> None:
    assert tools.match_tool(message) is None
    with pytest.raises(tools.ToolInputError):
        tools.run_tool("calculator", message)


@pytest.mark.parametrize(
    "message",
    [
        "Solve x^2 = 4 for x",
        "Write a Python script that prints 2+2",
        "2024/05/01",
        "rate this 5/10",
        "What is 2+2 in binary?",
    ],
)
def test_calculator_does_not_hijack_non_arithmetic_requests(message: str) -> None:
    assert tools.match_tool(message) is None


def test_clock_uses_local_timezone_and_rejects_remote_or_factual_questions(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fixed = datetime(2026, 12, 17, 4, 5, tzinfo=timezone(timedelta(hours=4), "GST"))
    monkeypatch.setattr(tools, "_local_now", lambda: fixed)

    time_result = tools.run_tool("clock", "What time is it?")
    assert time_result.output == "It is 04:05 (GST)."
    assert time_result.data["date"] == "2026-12-17"
    assert time_result.data["weekday"] == "Thursday"

    date_result = tools.run_tool("clock", "What is today's date?")
    assert date_result.output == "Today is Thursday, 17 December 2026."

    assert tools.run_tool("clock", "What day is today?").output == "Today is Thursday."
    assert (
        tools.run_tool("clock", "What is the date and time?").output
        == "It is Thursday, 17 December 2026, 04:05 (GST)."
    )
    assert tools.run_tool("clock", "Can you tell me what time it is?").output.startswith(
        "It is 04:05"
    )
    assert tools.match_tool("What time is it in Tokyo?") is None
    assert tools.match_tool("What is the date of the French Revolution?") is None


def test_unit_conversion_supports_common_lengths_masses_temperatures_and_times() -> None:
    assert tools.run_tool("unit_converter", "5 km to miles").output == "5 km = 3.10686 mi"
    assert (
        tools.run_tool("unit_converter", "convert 100 F to C").output
        == "100 °F = 37.7778 °C"
    )
    assert (
        tools.run_tool("unit_converter", "2 hours in minutes").output
        == "2 h = 120 min"
    )
    assert (
        tools.run_tool("unit_converter", "how many grams in 2 kg").output
        == "2 kg = 2000 g"
    )
    assert (
        tools.run_tool("unit_converter", "500 metres to feet").output
        == "500 m = 1640.42 ft"
    )
    assert (
        tools.run_tool("unit_converter", "1 lb to kg").output == "1 lb = 0.453592 kg"
    )
    assert (
        tools.run_tool("unit_converter", "100 degrees fahrenheit to celsius").output
        == "100 °F = 37.7778 °C"
    )
    assert (
        tools.run_tool("unit_converter", "how many minutes are there in 2 hours?").output
        == "2 h = 120 min"
    )
    assert tools.match_tool("5 kg to km") is None
    assert tools.match_tool("I ran 5 km today") is None


def test_tool_descriptors_have_metadata_and_working_examples(cuneifox_paths) -> None:
    rows = tools.list_tools()
    assert [row["id"] for row in rows] == list(tools.LOCAL_TOOL_IDS)
    for row in rows:
        assert row["name"]
        assert row["description"]
        assert row["examples"]
        assert row["enabled"] is True
        assert row["local"] is True
        assert row["ai_calls"] == 0
        for example in row["examples"]:
            result = tools.run_tool(row["id"], example)
            assert result.output
