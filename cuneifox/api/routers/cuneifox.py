"""Cuneifox Core API — local-first tools, extension registry and metrics.

Mounted at ``/api/cuneifox`` via ``cuneifox/modules/manifests/server.json``
with the ``learning`` auth policy, so restricted learning accounts with chat
access can manage their own local tools through the account-scoped path
service. Nothing in this router calls a language model.
"""

from __future__ import annotations

import asyncio
from typing import Any

from fastapi import APIRouter, HTTPException, Query, status
from pydantic import BaseModel, Field

from cuneifox.local import ai_relief as cuneifox_ai_relief
from cuneifox.local import metrics as cuneifox_metrics
from cuneifox.local import registry as cuneifox_registry
from cuneifox.local import settings as cuneifox_settings
from cuneifox.local import tools as cuneifox_tools

router = APIRouter()


class ToolToggleRequest(BaseModel):
    enabled: bool


class ToolRunRequest(BaseModel):
    input: str = Field(min_length=1, max_length=400)


class SettingsPatchRequest(BaseModel):
    """Local-first settings that are not individual tool toggles."""

    search_ai_planner: bool | None = None
    local_first_titles: bool | None = None


@router.get("/status")
async def cuneifox_status() -> dict[str, Any]:
    """Summarise local-first readiness, toggles and counters."""

    current = cuneifox_settings.get_settings()
    tool_rows = cuneifox_tools.list_tools()
    extensions = cuneifox_registry.list_extensions()
    metrics = cuneifox_metrics.public_metrics()
    return {
        "core": "cuneifox",
        "schema_version": current["schema_version"],
        "local_first": True,
        "ai_calls_required": 0,
        "tools": {
            "total": len(tool_rows),
            "enabled": sum(1 for row in tool_rows if row["enabled"]),
        },
        "extensions": {
            "total": len(extensions),
            "installed": sum(1 for row in extensions if row["status"] == "installed"),
        },
        "search": {
            "ai_planner": current["search"]["ai_planner"],
            "default": "deterministic",
        },
        "titles": {"local_first": current["titles"]["local_first"]},
        "metrics": metrics,
    }


@router.get("/tools")
async def list_local_tools() -> dict[str, Any]:
    """List local tools with descriptors, examples and persisted toggles."""

    return {"tools": cuneifox_tools.list_tools()}


@router.patch("/tools/{tool_id}")
async def toggle_local_tool(tool_id: str, payload: ToolToggleRequest) -> dict[str, Any]:
    """Enable or disable a wired local tool for the current account."""

    try:
        cuneifox_settings.set_tool_enabled(tool_id, payload.enabled)
    except KeyError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Unknown local tool",
        ) from None
    return {
        "updated": tool_id,
        "enabled": payload.enabled,
        "tools": cuneifox_tools.list_tools(),
    }


@router.post("/tools/{tool_id}/run")
async def run_local_tool(tool_id: str, payload: ToolRunRequest) -> dict[str, Any]:
    """Deterministically invoke a local tool for the Core page's try-it flow."""

    try:
        result = cuneifox_tools.run_tool(tool_id, payload.input)
    except KeyError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Unknown local tool",
        ) from None
    except cuneifox_tools.ToolInputError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from None
    cuneifox_metrics.record_tool_run(tool_id)
    return {
        "tool_id": result.tool_id,
        "name": result.name,
        "input": result.input,
        "output": result.output,
        "data": result.data,
        "enabled": bool(
            cuneifox_settings.get_settings()["tools"].get(tool_id, False)
        ),
        "local": True,
        "ai_calls": 0,
    }


@router.get("/extensions")
async def list_cuneifox_extensions() -> dict[str, Any]:
    """List built-in Cuneifox features and optional user extension manifests."""

    return {"extensions": cuneifox_registry.list_extensions()}


@router.get("/metrics")
async def local_first_metrics() -> dict[str, Any]:
    """Return persisted local-first counters and AI calls avoided."""

    return {"metrics": cuneifox_metrics.public_metrics()}


@router.get("/usage")
async def ai_relief_usage(
    timezone: str = Query("UTC", max_length=100),
    days: int = Query(30, ge=1, le=90),
) -> dict[str, Any]:
    """Return aggregate model usage for today and a recent window.

    Reads the durable usage ledger for the current account and returns only
    numbers plus provider/model/task names; prompts and answers are never read
    or returned.
    """

    try:
        snapshot = await asyncio.to_thread(
            cuneifox_ai_relief.ai_relief_snapshot,
            timezone_name=timezone,
            window_days=days,
        )
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid timezone",
        ) from None
    return snapshot


@router.patch("/settings")
async def update_cuneifox_settings(payload: SettingsPatchRequest) -> dict[str, Any]:
    """Persist local-first settings (AI search planner and local-first titles)."""

    if payload.search_ai_planner is None and payload.local_first_titles is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No supported Cuneifox Core setting was provided",
        )
    if payload.search_ai_planner is not None:
        cuneifox_settings.set_ai_planner_enabled(payload.search_ai_planner)
    if payload.local_first_titles is not None:
        cuneifox_settings.set_local_titles_enabled(payload.local_first_titles)
    return {"settings": cuneifox_settings.get_settings()}
