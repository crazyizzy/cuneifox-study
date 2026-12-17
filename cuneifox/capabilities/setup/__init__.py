"""Setup loop capability — Cuneifox inspecting and changing its own configuration."""

from cuneifox.capabilities.setup.capability import SetupCapability
from cuneifox.capabilities.setup.tools import SETUP_TOOL_NAMES, SETUP_TOOL_TYPES

__all__ = ["SETUP_TOOL_NAMES", "SETUP_TOOL_TYPES", "SetupCapability"]
