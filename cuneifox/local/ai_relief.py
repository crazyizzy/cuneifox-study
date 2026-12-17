"""Read-only model-usage rollups for the Cuneifox Core AI relief panel.

Reads the durable per-account LLM usage ledger through
:func:`cuneifox.services.llm.usage_ledger.usage_records` and sums the existing
``TurnUsage`` summaries already stored there; model accounting stays in the
ledger/metrics layer. Only aggregate numbers, provider/model names and task
(turn source) names leave this module — never prompts, responses, session or
turn ids, credentials or endpoint URLs.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta, timezone
import math
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from cuneifox.services.llm.usage_ledger import usage_records

_MAX_TOP = 5
_TOTAL_KEYS = (
    "calls",
    "tokens",
    "prompt_tokens",
    "completion_tokens",
    "generation_seconds",
    "duration_seconds",
    "estimated_calls",
)


def _number(value: Any) -> float:
    try:
        number = float(value or 0)
    except (TypeError, ValueError, OverflowError):
        return 0.0
    return number if math.isfinite(number) and number > 0 else 0.0


def _empty_totals() -> dict[str, float]:
    return {key: 0.0 for key in _TOTAL_KEYS}


def _summary_totals(summary: dict[str, Any]) -> dict[str, float]:
    calls = _number(summary.get("total_calls"))
    details = summary.get("call_details")
    if not calls and isinstance(details, list):
        calls = float(len(details))
    tokens = _number(summary.get("total_tokens"))
    if not tokens:
        tokens = _number(summary.get("prompt_tokens")) + _number(
            summary.get("completion_tokens")
        )
    return {
        "calls": calls,
        "tokens": tokens,
        "prompt_tokens": _number(summary.get("prompt_tokens")),
        "completion_tokens": _number(summary.get("completion_tokens")),
        "generation_seconds": _number(summary.get("generation_seconds")),
        "duration_seconds": _number(summary.get("duration_seconds")),
        "estimated_calls": _number(summary.get("estimated_calls")),
    }


def _add_totals(target: dict[str, float], values: dict[str, float]) -> None:
    for key in _TOTAL_KEYS:
        target[key] += values[key]


def _finalize_totals(values: dict[str, float]) -> dict[str, Any]:
    return {
        "calls": int(round(values["calls"])),
        "tokens": int(round(values["tokens"])),
        "prompt_tokens": int(round(values["prompt_tokens"])),
        "completion_tokens": int(round(values["completion_tokens"])),
        "generation_seconds": round(values["generation_seconds"], 3),
        "duration_seconds": round(values["duration_seconds"], 3),
        "estimated_calls": int(round(values["estimated_calls"])),
    }


def _add_model_usage(
    models: dict[tuple[str, str], dict[str, float]],
    *,
    provider: Any,
    model: Any,
    tokens: Any,
    generation_seconds: Any,
    estimated: bool = False,
) -> None:
    provider_name = str(provider or "").strip()
    model_name = str(model or "").strip() or "unknown"
    row = models[(provider_name, model_name)]
    row["calls"] += 1
    row["tokens"] += _number(tokens)
    if not estimated:
        row["generation_seconds"] += _number(generation_seconds)


def _add_task_usage(
    tasks: dict[str, dict[str, float]],
    source: str,
    totals: dict[str, float],
) -> None:
    row = tasks[source or "other"]
    row["calls"] += totals["calls"]
    row["tokens"] += totals["tokens"]
    row["generation_seconds"] += totals["generation_seconds"]


def _top_models(models: dict[tuple[str, str], dict[str, float]]) -> list[dict[str, Any]]:
    rows = [
        {
            "provider": provider,
            "model": model,
            "calls": int(round(values["calls"])),
            "tokens": int(round(values["tokens"])),
            "generation_seconds": round(values["generation_seconds"], 3),
        }
        for (provider, model), values in models.items()
    ]
    rows.sort(key=lambda row: (-row["calls"], -row["tokens"], row["model"], row["provider"]))
    return rows[:_MAX_TOP]


def _top_tasks(tasks: dict[str, dict[str, float]]) -> list[dict[str, Any]]:
    rows = [
        {
            "task": task,
            "calls": int(round(values["calls"])),
            "tokens": int(round(values["tokens"])),
            "generation_seconds": round(values["generation_seconds"], 3),
        }
        for task, values in tasks.items()
    ]
    rows.sort(key=lambda row: (-row["calls"], -row["tokens"], row["task"]))
    return rows[:_MAX_TOP]


def _local_now(zone: ZoneInfo) -> datetime:
    return datetime.now(zone)


def ai_relief_snapshot(
    *,
    timezone_name: str = "UTC",
    window_days: int = 30,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Return today's and the recent window's aggregate model usage.

    ``window_days`` counts calendar days in ``timezone_name`` including today.
    Raises ``ValueError`` when the timezone name is invalid.
    """

    try:
        zone = ZoneInfo(timezone_name)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ValueError("Invalid timezone") from exc
    days = max(1, min(int(window_days), 90))
    if now is None:
        now_local = _local_now(zone)
    else:
        aware = now if now.tzinfo is not None else now.replace(tzinfo=timezone.utc)
        now_local = aware.astimezone(zone)
    today_start = now_local.replace(hour=0, minute=0, second=0, microsecond=0)
    window_start = today_start - timedelta(days=days - 1)

    records = usage_records(window_start.timestamp(), now_local.timestamp())
    today_totals = _empty_totals()
    window_totals = _empty_totals()
    models: dict[tuple[str, str], dict[str, float]] = defaultdict(
        lambda: {"calls": 0.0, "tokens": 0.0, "generation_seconds": 0.0}
    )
    tasks: dict[str, dict[str, float]] = defaultdict(
        lambda: {"calls": 0.0, "tokens": 0.0, "generation_seconds": 0.0}
    )
    today_ts = today_start.timestamp()
    for record in records:
        if not isinstance(record, dict):
            continue
        stamp = _number(record.get("created_at"))
        summaries = record.get("summaries") or []
        if not isinstance(summaries, list):
            continue
        in_today = stamp >= today_ts
        source = str(record.get("source") or "").strip()
        for summary in summaries:
            if not isinstance(summary, dict):
                continue
            totals = _summary_totals(summary)
            _add_totals(window_totals, totals)
            if in_today:
                _add_totals(today_totals, totals)
            _add_task_usage(tasks, source, totals)
            details = summary.get("call_details")
            if isinstance(details, list) and details:
                for call in details:
                    if not isinstance(call, dict):
                        continue
                    tokens = _number(call.get("total_tokens"))
                    if not tokens:
                        tokens = _number(call.get("prompt_tokens")) + _number(
                            call.get("completion_tokens")
                        )
                    _add_model_usage(
                        models,
                        provider=call.get("provider"),
                        model=call.get("model"),
                        tokens=tokens,
                        generation_seconds=call.get("generation_seconds"),
                        estimated=bool(call.get("estimated")),
                    )
            else:
                _add_model_usage(
                    models,
                    provider=summary.get("provider"),
                    model=summary.get("model"),
                    tokens=totals["tokens"],
                    generation_seconds=totals["generation_seconds"],
                )

    return {
        "source": "usage_ledger",
        "generated_at": now_local.astimezone(timezone.utc)
        .isoformat(timespec="seconds")
        .replace("+00:00", "Z"),
        "timezone": timezone_name,
        "window_days": days,
        "today": {
            "start": today_start.isoformat(),
            "end": now_local.isoformat(),
            **_finalize_totals(today_totals),
        },
        "window": {
            "start": window_start.isoformat(),
            "end": now_local.isoformat(),
            "days": days,
            **_finalize_totals(window_totals),
        },
        "top_models": _top_models(models),
        "top_tasks": _top_tasks(tasks),
    }


__all__ = ["ai_relief_snapshot"]
