"""Read-only AI usage rollups for the Core AI relief panel."""

from __future__ import annotations

from datetime import datetime, timezone
import json

import pytest

from cuneifox.local.ai_relief import ai_relief_snapshot
from cuneifox.services.llm import usage_ledger


def _record(
    call_id: str,
    *,
    started_at: datetime,
    model: str,
    provider: str,
    source: str,
    prompt_tokens: int,
    completion_tokens: int,
    generation_seconds: float,
) -> None:
    usage_ledger.record_call(
        usage_ledger.ledger_path(),
        {
            "call_id": call_id,
            "model": model,
            "provider": provider,
            "status": "completed",
            "estimated": False,
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": prompt_tokens + completion_tokens,
            "duration_seconds": generation_seconds + 1.0,
            "generation_seconds": generation_seconds,
        },
        started_at=started_at.timestamp(),
        session_id="secret-session",
        turn_id="secret-turn",
        source=source,
    )


def test_ai_relief_snapshot_splits_today_and_window_and_hides_content() -> None:
    now = datetime(2026, 12, 17, 12, 0, tzinfo=timezone.utc)
    _record(
        "secret-call-1",
        started_at=datetime(2026, 12, 17, 9, 0, tzinfo=timezone.utc),
        model="llama3",
        provider="ollama",
        source="chat",
        prompt_tokens=100,
        completion_tokens=50,
        generation_seconds=2.5,
    )
    _record(
        "secret-call-2",
        started_at=datetime(2026, 12, 17, 10, 0, tzinfo=timezone.utc),
        model="llama3",
        provider="ollama",
        source="chat",
        prompt_tokens=200,
        completion_tokens=100,
        generation_seconds=3.5,
    )
    _record(
        "secret-call-3",
        started_at=datetime(2026, 12, 7, 8, 0, tzinfo=timezone.utc),
        model="gpt-x",
        provider="openai",
        source="deep_solve",
        prompt_tokens=300,
        completion_tokens=150,
        generation_seconds=4.0,
    )
    _record(
        "secret-call-old",
        started_at=datetime(2026, 11, 7, 8, 0, tzinfo=timezone.utc),
        model="old-model",
        provider="old-provider",
        source="chat",
        prompt_tokens=999,
        completion_tokens=999,
        generation_seconds=9.0,
    )

    snapshot = ai_relief_snapshot(timezone_name="UTC", window_days=30, now=now)

    assert snapshot["source"] == "usage_ledger"
    assert snapshot["timezone"] == "UTC"
    assert snapshot["window_days"] == 30
    assert snapshot["today"]["calls"] == 2
    assert snapshot["today"]["tokens"] == 450
    assert snapshot["today"]["generation_seconds"] == 6.0
    assert snapshot["window"]["calls"] == 3
    assert snapshot["window"]["tokens"] == 900
    assert snapshot["window"]["generation_seconds"] == 10.0
    assert snapshot["window"]["days"] == 30

    assert snapshot["top_models"][0] == {
        "provider": "ollama",
        "model": "llama3",
        "calls": 2,
        "tokens": 450,
        "generation_seconds": 6.0,
    }
    assert snapshot["top_models"][1]["model"] == "gpt-x"
    assert snapshot["top_tasks"][0] == {
        "task": "chat",
        "calls": 2,
        "tokens": 450,
        "generation_seconds": 6.0,
    }
    assert snapshot["top_tasks"][1]["task"] == "deep_solve"
    assert all(row["model"] != "old-model" for row in snapshot["top_models"])

    serialized = json.dumps(snapshot)
    for private in (
        "secret-session",
        "secret-turn",
        "secret-call",
        "secret prompt",
        "secret answer",
    ):
        assert private not in serialized


def test_ai_relief_snapshot_rejects_invalid_timezone_and_tolerates_empty_ledger() -> None:
    with pytest.raises(ValueError):
        ai_relief_snapshot(timezone_name="not/a/timezone")

    snapshot = ai_relief_snapshot(
        timezone_name="UTC",
        window_days=30,
        now=datetime(2026, 12, 17, 12, 0, tzinfo=timezone.utc),
    )
    assert snapshot["today"]["calls"] == 0
    assert snapshot["window"]["tokens"] == 0
    assert snapshot["top_models"] == []
    assert snapshot["top_tasks"] == []
