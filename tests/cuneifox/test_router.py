"""Cuneifox Core API router and learner-surface mapping."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from cuneifox.api.routers import cuneifox as router_module
from cuneifox.api.routers.auth import _learning_surface_for_path
from cuneifox.modules import catalog


def _client(cuneifox_paths) -> TestClient:
    app = FastAPI()
    app.include_router(router_module.router, prefix="/api/cuneifox")
    return TestClient(app)


def test_router_registers_expected_paths() -> None:
    paths = {route.path for route in router_module.router.routes}
    assert {
        "/status",
        "/tools",
        "/tools/{tool_id}",
        "/tools/{tool_id}/run",
        "/extensions",
        "/metrics",
        "/usage",
        "/settings",
    } <= paths


def test_learning_surface_allows_cuneifox_for_chat_learners() -> None:
    assert _learning_surface_for_path("/api/cuneifox") == "chat"
    assert _learning_surface_for_path("/api/cuneifox/status") == "chat"
    assert _learning_surface_for_path("/api/cuneifox/tools/calculator/run", "POST") == "chat"
    assert _learning_surface_for_path("/api/cuneifox-private") == ""


def test_server_manifest_mounts_the_router_with_the_learning_policy() -> None:
    rows = [
        row
        for row in catalog.manifests()["server"]["routes"]
        if row["reference"] == "cuneifox.api.routers.cuneifox:router"
    ]
    assert len(rows) == 1
    assert rows[0]["options"]["prefix"] == "/api/cuneifox"
    assert rows[0]["auth"] == "learning"


def test_status_tools_toggle_run_extensions_and_metrics(cuneifox_paths) -> None:
    client = _client(cuneifox_paths)

    status = client.get("/api/cuneifox/status")
    assert status.status_code == 200
    assert status.json()["local_first"] is True
    assert status.json()["tools"] == {"total": 3, "enabled": 3}
    assert status.json()["search"] == {"ai_planner": False, "default": "deterministic"}
    assert status.json()["titles"] == {"local_first": True}

    tools_response = client.get("/api/cuneifox/tools")
    assert tools_response.status_code == 200
    tool_rows = tools_response.json()["tools"]
    assert [row["id"] for row in tool_rows] == ["calculator", "clock", "unit_converter"]
    assert all(row["enabled"] for row in tool_rows)

    toggled = client.patch("/api/cuneifox/tools/calculator", json={"enabled": False})
    assert toggled.status_code == 200
    assert toggled.json()["tools"][0]["enabled"] is False
    assert (
        client.patch("/api/cuneifox/tools/unknown", json={"enabled": False}).status_code
        == 404
    )

    run = client.post("/api/cuneifox/tools/calculator/run", json={"input": "2+2"})
    assert run.status_code == 200
    assert run.json()["output"] == "2+2 = 4"
    assert run.json()["ai_calls"] == 0
    assert (
        client.post("/api/cuneifox/tools/calculator/run", json={"input": "hello"}).status_code
        == 422
    )
    assert (
        client.post("/api/cuneifox/tools/nope/run", json={"input": "2+2"}).status_code
        == 404
    )

    extensions = client.get("/api/cuneifox/extensions").json()["extensions"]
    extension_ids = {row["id"] for row in extensions}
    assert {
        "local-tools",
        "data-studio",
        "quiz-latex-reports",
        "theme-art",
        "fox-pet",
    } <= extension_ids

    metrics = client.get("/api/cuneifox/metrics").json()["metrics"]
    assert metrics["tool_runs"] == 1
    assert metrics["ai_calls_avoided"] == 0

    planner = client.patch("/api/cuneifox/settings", json={"search_ai_planner": True})
    assert planner.status_code == 200
    assert planner.json()["settings"]["search"]["ai_planner"] is True
    titles = client.patch("/api/cuneifox/settings", json={"local_first_titles": False})
    assert titles.status_code == 200
    assert titles.json()["settings"]["titles"]["local_first"] is False
    assert (
        client.patch("/api/cuneifox/settings", json={}).status_code == 400
    )

    usage = client.get("/api/cuneifox/usage?timezone=UTC&days=30")
    assert usage.status_code == 200
    assert {"today", "window", "top_models", "top_tasks", "timezone"} <= set(usage.json())
    assert (
        client.get("/api/cuneifox/usage?timezone=not/a/timezone").status_code == 400
    )
