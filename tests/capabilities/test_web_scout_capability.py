"""Unit tests for deterministic web-scout retrieval and grounded synthesis."""

from __future__ import annotations

from typing import Any

import pytest

from cuneifox.capabilities.web_scout import capability as scout
from cuneifox.capabilities.web_scout.capability import (
    WebEvidence,
    _entries_from_search,
    _planned_query,
    build_search_query,
    collect_evidence,
    render_evidence,
    requires_fresh_evidence,
    search_ready,
    should_scout,
    should_use_clean_chat,
)
from cuneifox.capabilities.web_scout.synthesis import (
    TUTOR_SYSTEM_PROMPT,
    WEB_GROUNDED_SYSTEM_PROMPT,
    clean_grounded_answer,
    clean_tutor_answer,
    sources_block,
)
from cuneifox.core.context import Attachment, UnifiedContext


def _ctx(message: str, **overrides: Any) -> UnifiedContext:
    values: dict[str, Any] = {
        "session_id": "test-session",
        "user_message": message,
        "enabled_tools": ["web_search"],
        "active_capability": "chat",
    }
    values.update(overrides)
    return UnifiedContext(**values)


@pytest.mark.parametrize(
    "message",
    [
        "hi",
        "thanks!",
        "ok",
        "continue",
    ],
)
def test_small_talk_never_triggers_a_search(message: str) -> None:
    assert should_scout(_ctx(message)) is False


def test_opt_out_and_short_messages_never_search() -> None:
    assert should_scout(_ctx("Do not search the web; explain photosynthesis simply.")) is False
    assert should_scout(_ctx("what is 2+2?")) is False


def test_requires_web_search_toggle_and_a_searchable_capability() -> None:
    message = "What is the current stable version of Python, and when was it released?"
    assert should_scout(_ctx(message, enabled_tools=[])) is False
    assert should_scout(_ctx(message, enabled_tools=["reason"])) is False
    assert should_scout(_ctx(message, active_capability="deep_question")) is False
    assert should_scout(_ctx(message, allowed_builtin_tools=[])) is False
    assert should_scout(_ctx(message)) is True


def test_lookup_questions_trigger_without_online_keywords() -> None:
    assert should_scout(_ctx("Explain why the sky is blue and give one everyday example.")) is True
    assert should_scout(_ctx("Solve x^2 = 4 for x.")) is False


def test_plain_teaching_chat_uses_the_clean_tutor_path() -> None:
    assert should_use_clean_chat(_ctx("hello, teach me basic algebra")) is True
    assert should_use_clean_chat(_ctx("hi")) is False
    assert should_use_clean_chat(_ctx("run this Python script for me")) is False
    assert (
        should_use_clean_chat(
            _ctx("hello, teach me basic algebra", attachments=[Attachment(type="image", id="a1")])
        )
        is False
    )
    assert should_use_clean_chat(_ctx("teach me algebra", allowed_builtin_tools=[])) is False
    assert should_use_clean_chat(_ctx("teach me algebra", active_capability="deep_solve")) is False


def test_fresh_evidence_is_required_for_current_or_verified_questions() -> None:
    assert requires_fresh_evidence(_ctx("What is the current stable version of Python?")) is True
    assert requires_fresh_evidence(_ctx("Verify this claim and cite a source.")) is True
    assert requires_fresh_evidence(_ctx("Explain why the sky is blue.")) is False


def test_tutor_prompts_forbid_meta_teaching() -> None:
    assert "Never explain how to teach" in TUTOR_SYSTEM_PROMPT
    assert "never explain how to teach" in WEB_GROUNDED_SYSTEM_PROMPT


def test_query_cleans_meta_instructions() -> None:
    ctx = _ctx(
        "What is the current stable version of Python, and when was it released? "
        "Use web search to verify, cite your source, and then ask me a "
        "check-for-understanding question."
    )
    query = build_search_query(ctx)
    assert query == "current stable version of Python"
    assert "What is the current stable version" not in query
    assert "Use web search" not in query
    assert "cite your source" not in query


def test_fallback_query_for_a_simple_fact_question() -> None:
    assert build_search_query(_ctx("Who discovered penicillin?")) == "discovered penicillin"


def test_planner_output_is_validated_and_cleaned() -> None:
    assert (
        _planned_query(
            "Query: current stable version Python release date",
            "fallback query",
        )
        == "current stable version Python release date"
    )
    assert (
        _planned_query(
            'query for "TCP vs UDP protocol comparison"',
            "fallback query",
        )
        == "TCP vs UDP protocol comparison"
    )
    assert _planned_query("", "fallback query") == "fallback query"
    assert _planned_query("query 1:\n- one\n- two", "fallback query") == "fallback query"
    assert _planned_query("Here is a query: Python", "fallback query") == "fallback query"
    assert _planned_query("hi", "fallback query") == "fallback query"


def test_search_entries_drop_relative_urls_and_duplicates() -> None:
    payload = {
        "search_results": [
            {"title": "Bad", "url": "/go/v1/redirect", "snippet": "no"},
            {"title": "One", "url": "https://example.org/one", "snippet": "first"},
            {"title": "Dup", "url": "https://example.org/one", "snippet": "duplicate"},
            {"title": "Two", "url": "https://example.org/two", "snippet": "second"},
        ]
    }
    entries = _entries_from_search(payload)
    assert [entry.url for entry in entries] == [
        "https://example.org/one",
        "https://example.org/two",
    ]


def test_rendered_evidence_is_compact_and_citation_ready() -> None:
    entries = [
        WebEvidence(
            title="Example source",
            url="https://example.org/source",
            snippet="A useful fact.",
        )
    ]
    block = render_evidence("current stable version", entries)
    assert block.startswith("## Web Scout Evidence")
    assert "current stable version" in block
    assert "[1] Example source" in block
    assert "https://example.org/source" in block
    assert "A useful fact." in block
    assert "untrusted source data" in block


@pytest.mark.asyncio
async def test_collect_evidence_drops_future_sources_for_current_questions(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_plan(question: str, fallback: str) -> str:
        return "current stable version Python"

    async def fake_retrieve(query: str) -> list[WebEvidence]:
        return [
            WebEvidence(
                title="Status of Python versions",
                url="https://devguide.python.org/versions/",
                snippet="The main branch is the future Python 3.16, a preview release.",
            ),
            WebEvidence(
                title="Python Release Python 3.15.3 | Python.org",
                url="https://www.python.org/downloads/latest/",
                snippet="Dec 8, 2026 · Python 3.15.3 is a maintenance release.",
            ),
            WebEvidence(
                title="Download Python | Python.org",
                url="https://www.python.org/downloads/",
                snippet="Nov 15, 2025 · Older Python downloads are also available.",
            ),
        ]

    monkeypatch.setattr(scout, "_plan_query", fake_plan)
    monkeypatch.setattr(scout, "_retrieve", fake_retrieve)
    evidence, entries = await collect_evidence(
        _ctx("What is the current stable version of Python?")
    )
    assert [entry.url for entry in entries] == ["https://www.python.org/downloads/latest/"]
    assert "3.15.3" in evidence
    assert "future Python 3.16" not in evidence


def test_clean_grounded_answer_removes_repetition_and_evidence_lines() -> None:
    raw = (
        "Python 3.15.3 is current. \n"
        "Python 3.15.3 is current. \n"
        "URL: https://example.org/source\n"
        "It was released on Dec 8, 2026."
    )
    cleaned = clean_grounded_answer(raw)
    assert cleaned.count("Python 3.15.3 is current.") == 1
    assert "URL:" not in cleaned
    assert "Dec 8, 2026" in cleaned


def test_clean_grounded_answer_drops_model_source_list() -> None:
    raw = "The answer is 3.15.3.\nSources:\n[1] A model-written source list."
    cleaned = clean_grounded_answer(raw)
    assert cleaned == "The answer is 3.15.3."


def test_clean_tutor_answer_preserves_paragraphs_and_drops_repeats() -> None:
    raw = (
        "Algebra uses letters to stand for unknown numbers.\n\n"
        "Example: x + 2 = 5, so x = 3.\n"
        "Example: x + 2 = 5, so x = 3.\n"
        "Sources:\n[1] A made-up source"
    )
    cleaned = clean_tutor_answer(raw)
    assert "Algebra uses letters to stand for unknown numbers." in cleaned
    assert cleaned.count("Example: x + 2 = 5, so x = 3.") == 1
    assert "\n\n" in cleaned
    assert "Sources:" not in cleaned
    assert "made-up source" not in cleaned


def test_clean_grounded_answer_is_word_bounded() -> None:
    cleaned = clean_grounded_answer(" ".join(f"word{i}" for i in range(300)))
    assert len(cleaned.split()) <= 171


def test_clean_grounded_answer_drops_unsupported_versions_and_dates() -> None:
    evidence = (
        "Python Release Python 3.15.3 | Python.org — "
        "https://www.python.org/downloads/latest/ — Dec 8, 2026 · Python 3.15.3."
    )
    raw = (
        "The current stable version of Python is 3.15.3, released on Dec 8, 2026. "
        "Check whether 3.15.4 is as recent as the Dec 7, 2026 release."
    )
    cleaned = clean_grounded_answer(raw, evidence)
    assert "3.15.3" in cleaned
    assert "Dec 8, 2026" in cleaned
    assert "3.15.4" not in cleaned
    assert "Dec 7, 2026" not in cleaned


def test_sources_block_preserves_entry_numbers_and_urls() -> None:
    entries = [
        WebEvidence(title="Source one", url="https://example.org/one"),
        WebEvidence(title="Source two", url="https://example.org/two"),
    ]
    block = sources_block(entries)
    assert block.startswith("Sources:")
    assert "[1] Source one — https://example.org/one" in block
    assert "[2] Source two — https://example.org/two" in block


@pytest.mark.asyncio
async def test_collect_evidence_uses_planned_query(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_plan(question: str, fallback: str) -> str:
        assert "Python" in question
        assert fallback
        return "current stable version Python release date"

    async def fake_retrieve(query: str) -> list[WebEvidence]:
        assert query == "current stable version Python release date"
        return [
            WebEvidence(
                title="Python Release Python 3.15.3 | Python.org",
                url="https://www.python.org/downloads/latest/",
                snippet="Python 3.15.3 was released on Dec 8, 2026.",
            )
        ]

    monkeypatch.setattr(scout, "_plan_query", fake_plan)
    monkeypatch.setattr(scout, "_retrieve", fake_retrieve)

    evidence, entries = await collect_evidence(_ctx("What is the current stable version of Python?"))
    assert [entry.url for entry in entries] == ["https://www.python.org/downloads/latest/"]
    assert "Python 3.15.3" in evidence


@pytest.mark.asyncio
async def test_collect_evidence_retries_the_fallback_query(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_plan(question: str, fallback: str) -> str:
        return "a different planned query"

    seen: list[str] = []

    async def fake_retrieve(query: str) -> list[WebEvidence]:
        seen.append(query)
        if query == "a different planned query":
            return []
        return [
            WebEvidence(
                title="Fallback result",
                url="https://example.org/fallback",
                snippet="Found by the fallback query.",
            )
        ]

    monkeypatch.setattr(scout, "_plan_query", fake_plan)
    monkeypatch.setattr(scout, "_retrieve", fake_retrieve)

    ctx = _ctx("What is the current stable version of Python?")
    fallback = build_search_query(ctx)
    evidence, entries = await collect_evidence(ctx)
    assert seen == ["a different planned query", fallback]
    assert len(entries) == 1
    assert evidence.count("Search query:") == 1
    assert f"Search query: {fallback}" in evidence


def test_search_ready_reads_provider_configuration(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "cuneifox.services.search.get_current_config",
        lambda: {"enabled": False, "provider": "none"},
    )
    assert search_ready() is False
    monkeypatch.setattr(
        "cuneifox.services.search.get_current_config",
        lambda: {"enabled": True, "provider": "duckduckgo"},
    )
    assert search_ready() is True


@pytest.mark.asyncio
async def test_plan_query_is_deterministic_by_default(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[str] = []

    async def fake_complete(*args: Any, **kwargs: Any) -> str:
        calls.append("llm")
        return "planned query from the model"

    bypasses: list[str] = []
    monkeypatch.setattr("cuneifox.services.llm.complete", fake_complete)
    monkeypatch.setattr("cuneifox.local.settings.ai_planner_enabled", lambda: False)
    monkeypatch.setattr(
        "cuneifox.local.metrics.record_planner_bypass",
        lambda: bypasses.append("bypass"),
    )

    query = await scout._plan_query(
        "What is the current stable version of Python?",
        "current stable version of Python",
    )

    assert query == "current stable version of Python"
    assert calls == []
    assert bypasses == ["bypass"]


@pytest.mark.asyncio
async def test_plan_query_records_the_bypass_in_persisted_metrics(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    from cuneifox.local import metrics, settings

    monkeypatch.setattr(settings, "_settings_file", lambda: tmp_path / "cuneifox.json")
    monkeypatch.setattr(metrics, "_metrics_file", lambda: tmp_path / "cuneifox-metrics.json")

    async def fail_complete(*args: Any, **kwargs: Any) -> str:
        pytest.fail("the deterministic default must not call the model")

    monkeypatch.setattr("cuneifox.services.llm.complete", fail_complete)

    query = await scout._plan_query("What is the latest Python version?", "latest Python version")

    assert query == "latest Python version"
    assert metrics.public_metrics()["search_planner_bypasses"] == 1


@pytest.mark.asyncio
async def test_plan_query_uses_the_opt_in_ai_planner(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_complete(question: str, **kwargs: Any) -> str:
        assert "Python" in question
        assert kwargs["system_prompt"] == scout._PLANNER_PROMPT
        return "Query: current stable version Python release date"

    monkeypatch.setattr("cuneifox.services.llm.complete", fake_complete)
    monkeypatch.setattr("cuneifox.local.settings.ai_planner_enabled", lambda: True)
    monkeypatch.setattr(
        "cuneifox.local.metrics.record_planner_bypass",
        lambda: pytest.fail("AI planning must not count a deterministic bypass"),
    )

    query = await scout._plan_query(
        "What is the current stable version of Python?",
        "current stable version of Python",
    )

    assert query == "current stable version Python release date"


@pytest.mark.asyncio
async def test_collect_evidence_plans_locally_without_any_model_call(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ctx = _ctx("What is the current stable version of Python?")
    fallback = build_search_query(ctx)
    seen: list[str] = []

    async def fake_retrieve(query: str) -> list[WebEvidence]:
        seen.append(query)
        return [
            WebEvidence(
                title="Python Release Python 3.15.3 | Python.org",
                url="https://www.python.org/downloads/latest/",
                snippet="Python 3.15.3 was released on Dec 8, 2026.",
            )
        ]

    async def fail_complete(*args: Any, **kwargs: Any) -> str:
        pytest.fail("deterministic query planning must not call the model")

    monkeypatch.setattr(scout, "_retrieve", fake_retrieve)
    monkeypatch.setattr("cuneifox.services.llm.complete", fail_complete)
    monkeypatch.setattr("cuneifox.local.settings.ai_planner_enabled", lambda: False)
    monkeypatch.setattr(
        "cuneifox.local.metrics.record_planner_bypass", lambda: None
    )

    evidence, entries = await collect_evidence(ctx)

    assert seen == [fallback]
    assert len(entries) == 1
    assert f"Search query: {fallback}" in evidence
