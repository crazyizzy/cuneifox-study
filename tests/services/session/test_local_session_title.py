"""Local model titles for short openings, without a title-model call."""

from __future__ import annotations

import asyncio
from contextlib import nullcontext
from types import SimpleNamespace

import pytest

from cuneifox.services.session.turns.title_service import (
    _local_fallback_session_title,
    _local_session_title,
)


@pytest.fixture(autouse=True)
def _isolate_local_first_paths(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    from cuneifox.local import metrics, settings

    monkeypatch.setattr(settings, "_settings_file", lambda: tmp_path / "cuneifox.json")
    monkeypatch.setattr(metrics, "_metrics_file", lambda: tmp_path / "cuneifox-metrics.json")


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Please explain the French Revolution.", "The French Revolution"),
        ("What is the chain rule?", "The chain rule"),
        ("What is the difference between mitosis and meiosis?", "The difference between mitosis and meiosis"),
        ("How does photosynthesis work in plants?", "How does photosynthesis work in plants"),
        ("请解释光合作用的过程", "光合作用的过程"),
    ],
)
def test_local_session_title_uses_concise_openings(raw: str, expected: str) -> None:
    assert _local_session_title(raw) == expected


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "What is 2+2?",
        "What is 12 * 7?",
        "12 + 7 * 3",
        "Please help me understand photosynthesis.",
        "Explain solving for x in basic algebra in two simple sentences.",
        "请用简单的话说明一下量子纠缠现象以及它在通信里的应用",
        "```python\nprint('hi')\n```",
        "https://example.com rocks",
    ],
)
def test_local_session_title_leaves_long_or_generic_openings_to_the_model(raw: str) -> None:
    assert _local_session_title(raw) == ""


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("12 + 7 * 3", "Quick calculation"),
        ("What is 2+2?", "Quick calculation"),
        ("What is 12 * 7?", "Quick calculation"),
        ("What is sqrt(144)?", "Quick calculation"),
        ("```python\nprint('hi')\n```", "Code question"),
        ("https://example.com", "Shared link"),
        (
            "Explain solving for x in basic algebra in two simple sentences.",
            "Solving for x in basic algebra in two…",
        ),
        (
            "请用简单的话说明一下量子纠缠现象以及它在通信里的应用",
            "用简单的话说明一下量子纠缠现象…",
        ),
    ],
)
def test_local_fallback_title_is_clean_and_never_a_bare_arithmetic_string(
    raw: str, expected: str
) -> None:
    assert _local_fallback_session_title(raw) == expected


class _Store:
    def __init__(self, first_user: str = "Please explain the French Revolution.") -> None:
        self.title = "New conversation"
        self.first_user = first_user

    async def get_session(self, session_id: str) -> dict[str, str]:
        return {"id": session_id, "title": self.title}

    async def get_messages(self, session_id: str) -> list[dict[str, str]]:
        return [
            {"role": "user", "content": self.first_user},
            {"role": "assistant", "content": "It began in 1789."},
        ]

    async def update_session_title(self, session_id: str, title: str) -> None:
        self.title = title


class _Runtime:
    def __init__(self, first_user: str = "Please explain the French Revolution.") -> None:
        self.store = _Store(first_user)

    async def _publish_live_event(self, execution: object, event: object) -> object:
        return event


def _run_title(
    monkeypatch: pytest.MonkeyPatch,
    runtime: _Runtime,
    *,
    provider_mode: str = "local",
    title_model_configured: bool = False,
) -> list[dict[str, object]]:
    import cuneifox.services.llm as llm
    import cuneifox.services.llm.config as llm_config
    import cuneifox.services.model_selection.tasks as tasks
    from cuneifox.services.session import turn_runtime

    calls: list[dict[str, object]] = []

    async def _stream(**kwargs: object):
        calls.append(kwargs)
        yield "AI title"

    monkeypatch.setattr(llm, "stream", _stream)
    monkeypatch.setattr(
        llm_config,
        "get_llm_config",
        lambda: SimpleNamespace(provider_mode=provider_mode),
    )
    monkeypatch.setattr(
        tasks,
        "task_service_configured",
        lambda *args, **kwargs: title_model_configured,
    )
    monkeypatch.setattr(tasks, "task_llm_scope", lambda *args, **kwargs: nullcontext())

    asyncio.run(
        turn_runtime.TurnRuntimeManager._maybe_generate_session_title(
            runtime,
            execution=object(),
            session_id="session-local",
            ui_language="en",
        )
    )
    return calls


def test_local_provider_short_title_skips_the_title_model(monkeypatch: pytest.MonkeyPatch) -> None:
    runtime = _Runtime()
    calls = _run_title(monkeypatch, runtime)
    assert runtime.store.title == "The French Revolution"
    assert calls == []


def test_local_provider_long_opening_uses_fallback_and_records_the_saving(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from cuneifox.local import metrics

    runtime = _Runtime("Explain solving for x in basic algebra in two simple sentences.")
    calls = _run_title(monkeypatch, runtime)

    assert runtime.store.title == "Solving for x in basic algebra in two…"
    assert calls == []
    assert metrics.public_metrics()["title_model_bypasses"] == 1
    assert metrics.public_metrics()["ai_calls_avoided"] == 1


@pytest.mark.parametrize(
    ("provider_mode", "title_model_configured"),
    [("local", True), ("cloud", False)],
)
def test_pinned_title_model_and_cloud_providers_still_use_the_model(
    monkeypatch: pytest.MonkeyPatch,
    provider_mode: str,
    title_model_configured: bool,
) -> None:
    from cuneifox.local import metrics

    runtime = _Runtime()
    calls = _run_title(
        monkeypatch,
        runtime,
        provider_mode=provider_mode,
        title_model_configured=title_model_configured,
    )

    assert runtime.store.title == "AI title"
    assert calls
    assert metrics.public_metrics()["title_model_bypasses"] == 0


def test_local_titles_toggle_off_restores_model_titles(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from cuneifox.local import metrics, settings

    settings.set_local_titles_enabled(False)
    runtime = _Runtime()
    calls = _run_title(monkeypatch, runtime)

    assert runtime.store.title == "AI title"
    assert calls
    assert metrics.public_metrics()["title_model_bypasses"] == 0
