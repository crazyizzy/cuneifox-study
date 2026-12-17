"""Chat integration: local tools answer before any AI path, with zero LLM calls."""

from __future__ import annotations

import asyncio
from typing import Any

import pytest

from cuneifox.agents.chat.capability import ChatCapability
from cuneifox.core.context import Attachment, UnifiedContext
from cuneifox.core.stream import StreamEvent, StreamEventType
from cuneifox.local import metrics, settings
from cuneifox.local.integration import try_local_answer
from cuneifox.runtime.stream_bus import StreamBus


async def _collect_events(run_coro) -> list[StreamEvent]:
    bus = StreamBus()
    events: list[StreamEvent] = []

    async def _consume() -> None:
        async for event in bus.subscribe():
            events.append(event)

    consumer = asyncio.create_task(_consume())
    await asyncio.sleep(0)
    await run_coro(bus)
    await asyncio.sleep(0)
    await bus.close()
    await consumer
    return events


def _ctx(message: str, **overrides: Any) -> UnifiedContext:
    values: dict[str, Any] = {
        "session_id": "test-session",
        "user_message": message,
        "active_capability": "chat",
    }
    values.update(overrides)
    return UnifiedContext(**values)


@pytest.mark.asyncio
async def test_enabled_local_tool_answers_without_running_the_ai_pipeline(
    monkeypatch: pytest.MonkeyPatch, cuneifox_paths
) -> None:
    pipeline_calls: list[str] = []

    class FakePipeline:
        def __init__(self, language: str = "en") -> None:
            self.language = language

        async def run(self, context: UnifiedContext, stream: StreamBus) -> None:
            pipeline_calls.append(context.user_message)

    monkeypatch.setattr("cuneifox.agents.chat.capability.AgenticChatPipeline", FakePipeline)

    events = await _collect_events(
        lambda bus: ChatCapability().run(_ctx("what is 2+2?"), bus)
    )

    assert any(
        event.type == StreamEventType.CONTENT
        and "2+2 = 4" in event.content
        and "no AI call" in event.content
        for event in events
    )
    result = next(event for event in events if event.type == StreamEventType.RESULT)
    assert result.source == "chat"
    assert result.metadata["engine"] == "cuneifox_local"
    assert result.metadata["local_tool"] == "calculator"
    assert result.metadata["response"].startswith("2+2 = 4")
    assert result.metadata["metadata"]["ai_calls"] == 0
    assert pipeline_calls == []

    current = metrics.public_metrics()
    assert current["local_answers_served"] == 1
    assert current["ai_calls_avoided"] == 1
    assert current["tool_runs_by_tool"] == {"calculator": 1}


@pytest.mark.asyncio
async def test_disabled_tool_falls_back_to_the_normal_tutor_path(
    monkeypatch: pytest.MonkeyPatch, cuneifox_paths
) -> None:
    settings.set_tool_enabled("calculator", False)
    pipeline_calls: list[str] = []

    class FakePipeline:
        def __init__(self, language: str = "en") -> None:
            self.language = language

        async def run(self, context: UnifiedContext, stream: StreamBus) -> None:
            pipeline_calls.append(context.user_message)
            await stream.content("tutor fallback", source="chat", stage="responding")

    monkeypatch.setattr("cuneifox.agents.chat.capability.AgenticChatPipeline", FakePipeline)
    monkeypatch.setattr(
        "cuneifox.capabilities.web_scout.capability.should_use_clean_chat",
        lambda context: False,
    )

    events = await _collect_events(
        lambda bus: ChatCapability().run(_ctx("what is 2+2?"), bus)
    )
    assert pipeline_calls == ["what is 2+2?"]
    assert any(
        event.type == StreamEventType.CONTENT and "tutor fallback" in event.content
        for event in events
    )
    assert metrics.public_metrics()["local_answers_served"] == 0


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "message",
    [
        "run this python script for 2+2",
        "write a file with the answer to 2+2",
        "explain 15% of 80",
        "solve x^2 = 4 for x",
        "What time is it in Tokyo?",
    ],
)
async def test_local_tools_never_hijack_action_coding_or_ambiguous_queries(
    message: str, cuneifox_paths
) -> None:
    bus = StreamBus()
    assert await try_local_answer(_ctx(message), bus) is False
    assert bus.public_content_snapshot(source="chat", stage="responding") == ()


@pytest.mark.asyncio
async def test_grounded_or_attached_turns_stay_on_the_tutor(cuneifox_paths) -> None:
    contexts = [
        _ctx("what is 2+2?", attachments=[Attachment(type="image", id="a1")]),
        _ctx("what is 2+2?", allowed_builtin_tools=[]),
        _ctx("what is 2+2?", metadata={"source_index": {"s1": "source"}}),
        _ctx("what is 2+2?", sidebar_context="selected passage"),
        _ctx("what is 2+2?", active_capability="deep_solve"),
    ]
    for context in contexts:
        assert await try_local_answer(context, StreamBus()) is False


@pytest.mark.asyncio
async def test_user_question_marker_is_isolated_from_injected_context(cuneifox_paths) -> None:
    message = "[Book Context]\nChapter 1\n\n[User Question]\nWhat time is it?"
    context = _ctx(message)
    assert await try_local_answer(context, StreamBus()) is True
    current = metrics.public_metrics()
    assert current["tool_runs_by_tool"] == {"clock": 1}
