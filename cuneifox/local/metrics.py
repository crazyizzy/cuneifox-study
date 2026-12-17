"""Persisted local-first counters for Cuneifox Core.

Counters live in the account-owned settings directory
(``data/user/settings/cuneifox-metrics.json``) so they are shared across
content workspaces and survive reloads. Writes are atomic and failures are
logged without ever breaking a chat or search turn.
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
import logging
from pathlib import Path
from typing import Any

from cuneifox.services.path_service import get_path_service
from cuneifox.services.settings.interface_settings import atomic_update

from .constants import LOCAL_TOOL_IDS, METRICS_FILENAME, SCHEMA_VERSION

logger = logging.getLogger(__name__)

_MAX_COUNT = 10**12
_MAX_TOOL_IDS = 32


def _metrics_file() -> Path:
    """Resolve on every call so a per-user path service routes per account."""

    return get_path_service().get_settings_dir() / METRICS_FILENAME


def _count(value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        return 0
    if value < 0:
        return 0
    return min(value, _MAX_COUNT)


def _tool_id(value: Any) -> str:
    return value if value in LOCAL_TOOL_IDS else "unknown"


def _timestamp(value: Any) -> str | None:
    return value if isinstance(value, str) and 0 < len(value) <= 40 else None


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _read_raw(path: Path) -> dict[str, Any]:
    try:
        with open(path, encoding="utf-8") as handle:
            loaded = json.load(handle)
    except FileNotFoundError:
        return {}
    except Exception:
        logger.warning("Cuneifox metrics file is unreadable; starting from zero", exc_info=True)
        return {}
    return loaded if isinstance(loaded, dict) else {}


def _by_tool(raw: dict[str, Any]) -> dict[str, int]:
    source = raw.get("tool_runs_by_tool")
    if not isinstance(source, dict):
        return {}
    result: dict[str, int] = {}
    for key, value in list(source.items())[:_MAX_TOOL_IDS]:
        if key not in LOCAL_TOOL_IDS:
            continue
        result[key] = _count(value)
    return result


def public_metrics() -> dict[str, Any]:
    """Return the current counters with the derived ``ai_calls_avoided`` total."""

    raw = _read_raw(_metrics_file())
    local_answers = _count(raw.get("local_answers_served"))
    planner_bypasses = _count(raw.get("search_planner_bypasses"))
    title_bypasses = _count(raw.get("title_model_bypasses"))
    return {
        "schema_version": SCHEMA_VERSION,
        "local_answers_served": local_answers,
        "search_planner_bypasses": planner_bypasses,
        "title_model_bypasses": title_bypasses,
        "ai_calls_avoided": local_answers + planner_bypasses + title_bypasses,
        "tool_runs": _count(raw.get("tool_runs")),
        "tool_runs_by_tool": _by_tool(raw),
        "last_local_answer_at": _timestamp(raw.get("last_local_answer_at")),
        "last_planner_bypass_at": _timestamp(raw.get("last_planner_bypass_at")),
        "last_title_bypass_at": _timestamp(raw.get("last_title_bypass_at")),
    }


def _increment_tool_run(raw: dict[str, Any], tool_id: str) -> dict[str, Any]:
    payload = dict(raw)
    payload["schema_version"] = SCHEMA_VERSION
    payload["tool_runs"] = _count(raw.get("tool_runs")) + 1
    by_tool = _by_tool(raw)
    by_tool[tool_id] = by_tool.get(tool_id, 0) + 1
    payload["tool_runs_by_tool"] = by_tool
    return payload


def _try_update(mutate: Any, label: str) -> None:
    try:
        atomic_update(_metrics_file(), mutate)
    except Exception:
        logger.warning("Cuneifox metrics could not record %s", label, exc_info=True)


def record_local_answer(tool_id: str) -> None:
    """Count a chat turn answered locally (one main-answer AI call avoided)."""

    safe_tool_id = _tool_id(tool_id)

    def mutate(stored: dict[str, Any]) -> dict[str, Any]:
        payload = _increment_tool_run(stored, safe_tool_id)
        payload["local_answers_served"] = _count(stored.get("local_answers_served")) + 1
        payload["last_local_answer_at"] = _now()
        return payload

    _try_update(mutate, "local answer")


def record_planner_bypass() -> None:
    """Count a search query planned deterministically (one planner call avoided)."""

    def mutate(stored: dict[str, Any]) -> dict[str, Any]:
        payload = dict(stored)
        payload["schema_version"] = SCHEMA_VERSION
        payload["search_planner_bypasses"] = _count(stored.get("search_planner_bypasses")) + 1
        payload["last_planner_bypass_at"] = _now()
        return payload

    _try_update(mutate, "planner bypass")


def record_tool_run(tool_id: str) -> None:
    """Count an explicit local-tool invocation (for example from the Core page)."""

    safe_tool_id = _tool_id(tool_id)

    def mutate(stored: dict[str, Any]) -> dict[str, Any]:
        return _increment_tool_run(stored, safe_tool_id)

    _try_update(mutate, "local tool run")


def record_title_bypass() -> None:
    """Count a new conversation titled locally instead of by a title model call."""

    def mutate(stored: dict[str, Any]) -> dict[str, Any]:
        payload = dict(stored)
        payload["schema_version"] = SCHEMA_VERSION
        payload["title_model_bypasses"] = _count(stored.get("title_model_bypasses")) + 1
        payload["last_title_bypass_at"] = _now()
        return payload

    _try_update(mutate, "local title")


__all__ = [
    "public_metrics",
    "record_local_answer",
    "record_planner_bypass",
    "record_title_bypass",
    "record_tool_run",
]
