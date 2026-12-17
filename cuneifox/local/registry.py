"""Extension registry for Cuneifox Core.

Built-in manifests live in ``cuneifox/local/extensions/*.json``. Optional
user manifests are read from ``<account user data>/cuneifox/extensions/*.json``
as discovery-only metadata: they cannot claim toggling, execution or a
non-internal link. Nothing in a manifest is ever executed.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
import re
from typing import Any

from cuneifox.services.path_service import get_path_service

from . import settings as cuneifox_settings
from .constants import LOCAL_TOOL_IDS, SCHEMA_VERSION

logger = logging.getLogger(__name__)

_BUILTIN_DIR = Path(__file__).with_name("extensions")
_MAX_USER_MANIFEST_BYTES = 64 * 1024
_MAX_USER_MANIFESTS = 50
_ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9._-]{1,63}$")
_ICON_PATTERN = re.compile(r"^[a-z0-9-]{1,32}$")
_KINDS = {"feature", "tool-pack"}


def _user_extensions_dir() -> Path:
    """Account-level user manifest directory.

    The settings directory stays account-owned even inside a content
    workspace, so its parent is the account's user data root regardless of
    which workspace is active for the request.
    """

    return get_path_service().get_settings_dir().parent / "cuneifox" / "extensions"


def _internal_href(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    href = value.strip()
    if (
        not href.startswith("/")
        or href.startswith("//")
        or len(href) > 200
        or any(char.isspace() for char in href)
    ):
        return None
    return href


def _load_manifest(path: Path, *, builtin: bool) -> dict[str, Any] | None:
    try:
        raw_bytes = path.read_bytes()
    except OSError:
        return None
    if len(raw_bytes) > _MAX_USER_MANIFEST_BYTES:
        logger.warning("Cuneifox extension manifest is too large: %s", path.name)
        return None
    try:
        raw = json.loads(raw_bytes.decode("utf-8"))
    except Exception:
        logger.warning("Cuneifox extension manifest is not valid JSON: %s", path.name)
        return None
    if not isinstance(raw, dict) or raw.get("schema_version") != SCHEMA_VERSION:
        return None
    identifier = raw.get("id")
    if not isinstance(identifier, str) or not _ID_PATTERN.fullmatch(identifier):
        return None
    name = raw.get("name")
    if not isinstance(name, str) or not name.strip() or len(name) > 80:
        return None
    description = raw.get("description")
    description = description.strip()[:400] if isinstance(description, str) else ""
    order = raw.get("order")
    order = order if type(order) is int and -1000 <= order <= 10000 else 100
    icon = raw.get("icon")
    icon = icon if isinstance(icon, str) and _ICON_PATTERN.fullmatch(icon) else "puzzle"
    kind = raw.get("kind")
    kind = kind if kind in _KINDS else "feature"
    href: str | None = None
    if raw.get("href") is not None:
        href = _internal_href(raw.get("href"))
        if href is None:
            logger.warning(
                "Cuneifox extension manifest has a non-internal link: %s", path.name
            )
            return None

    if builtin:
        wired = raw.get("wired") is True
        installed = raw.get("installed") is True
        link_only = raw.get("link_only") is True
        toggleable = raw.get("toggleable") is True
        raw_tools = raw.get("tools")
        tools = (
            [tool_id for tool_id in raw_tools if tool_id in LOCAL_TOOL_IDS]
            if isinstance(raw_tools, list)
            else []
        )
        # Only a wired tool-pack may advertise local tools, and feature
        # entries never claim toggling they do not implement.
        if not wired or kind != "tool-pack":
            tools = []
        if not wired:
            toggleable = False
        return {
            "id": identifier,
            "name": name.strip(),
            "description": description,
            "kind": kind,
            "icon": icon,
            "href": href,
            "order": order,
            "builtin": True,
            "source": "builtin",
            "wired": wired,
            "installed": installed,
            "link_only": link_only,
            "toggleable": toggleable,
            "tools": tools,
            "status": "installed" if installed and wired else "link",
        }

    # User manifests are discovery metadata only. They never gain wiring or a
    # toggle just by claiming one.
    return {
        "id": identifier,
        "name": name.strip(),
        "description": description,
        "kind": kind,
        "icon": icon,
        "href": href,
        "order": order,
        "builtin": False,
        "source": "user",
        "wired": False,
        "installed": False,
        "link_only": True,
        "toggleable": False,
        "tools": [],
        "status": "link",
    }


def list_extensions() -> list[dict[str, Any]]:
    """List built-in and user extension manifests, sorted for display."""

    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    if _BUILTIN_DIR.is_dir():
        for path in sorted(_BUILTIN_DIR.glob("*.json")):
            row = _load_manifest(path, builtin=True)
            if row is None or row["id"] in seen:
                continue
            rows.append(row)
            seen.add(row["id"])
    try:
        user_dir = _user_extensions_dir()
    except Exception:
        logger.warning("Cuneifox user extension directory is unavailable", exc_info=True)
        user_dir = None
    if user_dir is not None and user_dir.is_dir():
        loaded = 0
        for path in sorted(user_dir.glob("*.json")):
            if loaded >= _MAX_USER_MANIFESTS:
                break
            row = _load_manifest(path, builtin=False)
            if row is None:
                continue
            if row["id"] in seen:
                logger.warning(
                    "Cuneifox user extension manifest duplicates id %r", row["id"]
                )
                continue
            rows.append(row)
            seen.add(row["id"])
            loaded += 1
    return sorted(rows, key=lambda row: (row["order"], row["name"].lower(), row["id"]))


def set_local_tool_enabled(tool_id: str, enabled: bool) -> dict[str, Any]:
    """Delegate a local-tool toggle to the persisted settings store."""

    return cuneifox_settings.set_tool_enabled(tool_id, enabled)


__all__ = ["list_extensions", "set_local_tool_enabled"]
