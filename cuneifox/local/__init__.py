"""Cuneifox Core — the local-first deterministic layer.

The public helpers here answer small, unambiguous requests (arithmetic,
percentages, the local date/time and explicit unit conversions) without any
model call. See :mod:`cuneifox.local.tools` for the matchers,
:mod:`cuneifox.local.settings` for the persisted toggles and
:mod:`cuneifox.local.metrics` for the local-first counters.
"""

from __future__ import annotations

from .constants import DEFAULT_TOOL_ENABLED, LOCAL_TOOL_IDS, METRICS_FILENAME, SETTINGS_FILENAME
from .metrics import (
    public_metrics as read_metrics,
)
from .metrics import (
    record_local_answer,
    record_planner_bypass,
    record_title_bypass,
    record_tool_run,
)
from .settings import (
    ai_planner_enabled,
    get_settings,
    is_tool_enabled,
    local_titles_enabled,
    set_ai_planner_enabled,
    set_local_titles_enabled,
    set_tool_enabled,
)

__all__ = [
    "DEFAULT_TOOL_ENABLED",
    "LOCAL_TOOL_IDS",
    "METRICS_FILENAME",
    "SETTINGS_FILENAME",
    "ai_planner_enabled",
    "get_settings",
    "is_tool_enabled",
    "local_titles_enabled",
    "read_metrics",
    "record_local_answer",
    "record_planner_bypass",
    "record_title_bypass",
    "record_tool_run",
    "set_ai_planner_enabled",
    "set_local_titles_enabled",
    "set_tool_enabled",
]
