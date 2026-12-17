"""Persisted Cuneifox Core settings (``data/user/settings/cuneifox.json``).

Only the local-tool toggles, the Web Scout AI-planner opt-in and the
local-first title toggle live here. The store is read/written through the
caller's account-scoped path service and an atomic read-modify-write helper,
so a crash cannot leave a half-written file and unrelated settings files are
never touched.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from cuneifox.services.path_service import get_path_service
from cuneifox.services.settings.interface_settings import atomic_update

from .constants import (
    DEFAULT_TOOL_ENABLED,
    LOCAL_TOOL_IDS,
    SCHEMA_VERSION,
    SETTINGS_FILENAME,
)

logger = logging.getLogger(__name__)


def _settings_file() -> Path:
    """Resolve on every call so a per-user path service routes per account."""

    return get_path_service().get_settings_file(SETTINGS_FILENAME)


def _read_raw(path: Path) -> dict[str, Any]:
    try:
        with open(path, encoding="utf-8") as handle:
            loaded = json.load(handle)
    except FileNotFoundError:
        return {}
    except Exception:
        logger.warning("Cuneifox settings file is unreadable; using defaults", exc_info=True)
        return {}
    return loaded if isinstance(loaded, dict) else {}


def default_settings() -> dict[str, Any]:
    """Return the defaults without touching disk."""

    return {
        "schema_version": SCHEMA_VERSION,
        "tools": dict(DEFAULT_TOOL_ENABLED),
        "search": {"ai_planner": False},
        "titles": {"local_first": True},
    }


def get_settings() -> dict[str, Any]:
    """Return the validated settings view, merged with safe defaults."""

    raw = _read_raw(_settings_file())
    tools_raw = raw.get("tools") if isinstance(raw.get("tools"), dict) else {}
    search_raw = raw.get("search") if isinstance(raw.get("search"), dict) else {}
    titles_raw = raw.get("titles") if isinstance(raw.get("titles"), dict) else {}
    tools: dict[str, bool] = {}
    for tool_id in LOCAL_TOOL_IDS:
        value = tools_raw.get(tool_id)
        tools[tool_id] = value if isinstance(value, bool) else DEFAULT_TOOL_ENABLED[tool_id]
    planner = search_raw.get("ai_planner")
    local_titles = titles_raw.get("local_first")
    return {
        "schema_version": SCHEMA_VERSION,
        "tools": tools,
        "search": {"ai_planner": planner if isinstance(planner, bool) else False},
        "titles": {"local_first": local_titles if isinstance(local_titles, bool) else True},
    }


def is_tool_enabled(tool_id: str) -> bool:
    """Whether a local tool is enabled for this account (defaults to True)."""

    return bool(get_settings()["tools"].get(tool_id, DEFAULT_TOOL_ENABLED.get(tool_id, False)))


def _write_tools(tool_id: str, enabled: bool) -> dict[str, Any]:
    def mutate(stored: dict[str, Any]) -> dict[str, Any]:
        payload = dict(stored)
        payload["schema_version"] = SCHEMA_VERSION
        tools = dict(stored.get("tools")) if isinstance(stored.get("tools"), dict) else {}
        tools[tool_id] = enabled
        payload["tools"] = tools
        return payload

    atomic_update(_settings_file(), mutate)
    return get_settings()


def set_tool_enabled(tool_id: str, enabled: bool) -> dict[str, Any]:
    """Persist a local tool toggle and return the updated settings view."""

    if tool_id not in LOCAL_TOOL_IDS:
        raise KeyError(tool_id)
    if not isinstance(enabled, bool):
        raise TypeError("enabled must be a boolean")
    return _write_tools(tool_id, enabled)


def _write_ai_planner(enabled: bool) -> dict[str, Any]:
    def mutate(stored: dict[str, Any]) -> dict[str, Any]:
        payload = dict(stored)
        payload["schema_version"] = SCHEMA_VERSION
        search = dict(stored.get("search")) if isinstance(stored.get("search"), dict) else {}
        search["ai_planner"] = enabled
        payload["search"] = search
        return payload

    atomic_update(_settings_file(), mutate)
    return get_settings()


def ai_planner_enabled() -> bool:
    """Whether Web Scout may use an LLM to plan search queries.

    Deterministic planning is the default; any read error keeps it that way.
    """

    try:
        return bool(get_settings()["search"]["ai_planner"])
    except Exception:
        logger.warning(
            "Cuneifox AI planner setting could not be read; using deterministic planning",
            exc_info=True,
        )
        return False


def set_ai_planner_enabled(enabled: bool) -> dict[str, Any]:
    """Persist the opt-in AI search-planner toggle."""

    if not isinstance(enabled, bool):
        raise TypeError("enabled must be a boolean")
    return _write_ai_planner(enabled)


def _write_local_titles(enabled: bool) -> dict[str, Any]:
    def mutate(stored: dict[str, Any]) -> dict[str, Any]:
        payload = dict(stored)
        payload["schema_version"] = SCHEMA_VERSION
        titles = dict(stored.get("titles")) if isinstance(stored.get("titles"), dict) else {}
        titles["local_first"] = enabled
        payload["titles"] = titles
        return payload

    atomic_update(_settings_file(), mutate)
    return get_settings()


def local_titles_enabled() -> bool:
    """Whether local providers should title new conversations without a model."""

    try:
        return bool(get_settings()["titles"]["local_first"])
    except Exception:
        logger.warning(
            "Cuneifox local-title setting could not be read; keeping local-first titles",
            exc_info=True,
        )
        return True


def set_local_titles_enabled(enabled: bool) -> dict[str, Any]:
    """Persist the local-first title toggle (default on)."""

    if not isinstance(enabled, bool):
        raise TypeError("enabled must be a boolean")
    return _write_local_titles(enabled)


__all__ = [
    "ai_planner_enabled",
    "default_settings",
    "get_settings",
    "is_tool_enabled",
    "local_titles_enabled",
    "set_ai_planner_enabled",
    "set_local_titles_enabled",
    "set_tool_enabled",
]
