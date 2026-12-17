"""Tests for the Feynman action on saved notebook favorites."""

from __future__ import annotations

import importlib

import pytest

pytest.importorskip("fastapi")

FastAPI = pytest.importorskip("fastapi").FastAPI
TestClient = pytest.importorskip("fastapi.testclient").TestClient

notebook_router = importlib.import_module("cuneifox.api.routers.notebook").router

from cuneifox.services.notebook.service import NotebookManager


def _build_app() -> FastAPI:
    app = FastAPI()
    app.include_router(notebook_router, prefix="/api")
    return app


@pytest.fixture
def manager(tmp_path, monkeypatch) -> NotebookManager:
    instance = NotebookManager(base_dir=str(tmp_path / "notebooks"))
    monkeypatch.setattr(
        "cuneifox.api.routers.notebook.notebook_manager",
        instance,
    )
    return instance


@pytest.fixture
def source(manager: NotebookManager) -> tuple[str, dict]:
    notebook_id = manager.create_notebook("Physics")["id"]
    record = manager.add_record(
        notebook_ids=[notebook_id],
        record_type="chat",
        title="Fourier transform",
        user_query="Explain the Fourier transform",
        output="The Fourier transform decomposes a signal into frequencies.",
    )["record"]
    return notebook_id, record


def test_feynman_action_saves_a_linked_record(manager, source, monkeypatch) -> None:
    calls: dict[str, object] = {}

    class FakeFeynmanAgent:
        def __init__(self, language: str = "en") -> None:
            calls["language"] = language

        async def generate(self, **kwargs) -> str:
            calls["kwargs"] = kwargs
            return (
                "## 1. In plain words\n"
                "It splits a wave into the pure notes it is made of.\n\n"
                "## 2. Jargon and gaps\n"
                "- Frequency: how often a wave repeats. How often does it repeat?\n\n"
                "## 3. Analogy\n"
                "A prism splits light into colours; sound has no prism.\n\n"
                "## 4. Teach it back\n"
                "1. What does a Fourier transform give you?\n\n"
                "### Answers and hints\n"
                "1. The frequencies and their strengths."
            )

    monkeypatch.setattr(
        "cuneifox.api.routers.notebook.NotebookFeynmanAgent",
        FakeFeynmanAgent,
    )
    notebook_id, record = source

    with TestClient(_build_app()) as client:
        response = client.post(
            f"/api/notebooks/{notebook_id}/records/{record['id']}/actions/feynman",
            json={"language": "zh"},
        )

    assert response.status_code == 200
    created = response.json()["record"]
    assert created["type"] == "feynman"
    assert created["title"] == "费曼检验：Fourier transform"
    assert created["metadata"]["source_record_id"] == record["id"]
    assert created["metadata"]["source_notebook_id"] == notebook_id
    assert created["metadata"]["source_record_type"] == "chat"
    assert created["summary"].startswith("It splits a wave")
    assert created["output"].startswith("## 1. In plain words")
    assert calls["language"] == "zh"
    assert calls["kwargs"]["output"].startswith("The Fourier transform")

    detail = manager.get_notebook(notebook_id)
    assert detail is not None
    assert [row["id"] for row in detail["records"]] == [record["id"], created["id"]]
    assert manager.get_record(notebook_id, record["id"]) is not None


def test_feynman_action_saves_nothing_when_the_model_fails(
    manager, source, monkeypatch
) -> None:
    class BrokenFeynmanAgent:
        def __init__(self, language: str = "en") -> None:
            pass

        async def generate(self, **_kwargs) -> str:
            raise RuntimeError("model unreachable")

    monkeypatch.setattr(
        "cuneifox.api.routers.notebook.NotebookFeynmanAgent",
        BrokenFeynmanAgent,
    )
    notebook_id, record = source

    with TestClient(_build_app()) as client:
        failed = client.post(
            f"/api/notebooks/{notebook_id}/records/{record['id']}/actions/feynman",
        )
        missing = client.post(
            f"/api/notebooks/{notebook_id}/records/nope/actions/feynman",
        )

    assert failed.status_code == 502
    assert "model unreachable" in failed.json()["detail"]
    assert missing.status_code == 404
    assert len(manager.get_records(notebook_id)) == 1
