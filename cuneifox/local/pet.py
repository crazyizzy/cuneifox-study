"""Persisted pet-fox state for Cuneifox.

The pet is app chrome, not user content: the store keeps one sleep flag and the
server timestamp of the last change. It lives in the account-owned settings
directory alongside the other local-first stores (``cuneifox.json`` and
``cuneifox-metrics.json``), so the same pet follows the account across content
workspaces and devices. Reads never create the file; the first change writes it
through the shared atomic read-modify-write helper.
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
import logging
from pathlib import Path
from typing import Any

from cuneifox.services.path_service import get_path_service
from cuneifox.services.settings.interface_settings import atomic_update

from .constants import SCHEMA_VERSION

logger = logging.getLogger(__name__)

PET_STATE_FILENAME = "cuneifox-pet.json"

# A stored timestamp is metadata only; keep it short and never trust the file.
_MAX_TIMESTAMP_LENGTH = 40


def _pet_file() -> Path:
    """Resolve on every call so a per-user path service routes per account."""

    return get_path_service().get_settings_file(PET_STATE_FILENAME)


def _now() -> str:
    """UTC timestamp with millisecond precision (parseable by browser Date)."""

    return (
        datetime.now(timezone.utc)
        .isoformat(timespec="milliseconds")
        .replace("+00:00", "Z")
    )


def _timestamp(value: Any) -> str | None:
    if isinstance(value, str) and 0 < len(value) <= _MAX_TIMESTAMP_LENGTH:
        return value
    return None


def default_pet_state() -> dict[str, Any]:
    """Return the safe defaults without touching disk."""

    return {
        "schema_version": SCHEMA_VERSION,
        "asleep": False,
        "updated_at": None,
    }


def _normalize(raw: dict[str, Any]) -> dict[str, Any]:
    asleep = raw.get("asleep")
    return {
        "schema_version": SCHEMA_VERSION,
        "asleep": asleep if isinstance(asleep, bool) else False,
        "updated_at": _timestamp(raw.get("updated_at")),
    }


def _read_raw(path: Path) -> dict[str, Any]:
    try:
        with open(path, encoding="utf-8") as handle:
            loaded = json.load(handle)
    except FileNotFoundError:
        return {}
    except Exception:
        logger.warning(
            "Cuneifox pet state file is unreadable; using defaults", exc_info=True
        )
        return {}
    return loaded if isinstance(loaded, dict) else {}


def get_pet_state() -> dict[str, Any]:
    """Return the stored sleep state, or safe defaults when nothing is stored."""

    return _normalize(_read_raw(_pet_file()))


def set_pet_state(asleep: bool) -> dict[str, Any]:
    """Persist the sleep flag and return the state now on disk."""

    if not isinstance(asleep, bool):
        raise TypeError("asleep must be a boolean")

    def mutate(_stored: dict[str, Any]) -> dict[str, Any]:
        return {
            "schema_version": SCHEMA_VERSION,
            "asleep": asleep,
            "updated_at": _now(),
        }

    atomic_update(_pet_file(), mutate)
    return get_pet_state()


__all__ = [
    "PET_STATE_FILENAME",
    "default_pet_state",
    "get_pet_state",
    "set_pet_state",
]
