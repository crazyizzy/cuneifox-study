"""Stable identifiers shared by the Cuneifox Core modules."""

from __future__ import annotations

SCHEMA_VERSION = 1

# Account-owned settings files. They live next to the existing
# interface/theme/system settings and never overwrite them.
SETTINGS_FILENAME = "cuneifox.json"
METRICS_FILENAME = "cuneifox-metrics.json"

LOCAL_TOOL_IDS: tuple[str, ...] = ("calculator", "clock", "unit_converter")
DEFAULT_TOOL_ENABLED: dict[str, bool] = {tool_id: True for tool_id in LOCAL_TOOL_IDS}

__all__ = [
    "DEFAULT_TOOL_ENABLED",
    "LOCAL_TOOL_IDS",
    "METRICS_FILENAME",
    "SCHEMA_VERSION",
    "SETTINGS_FILENAME",
]
