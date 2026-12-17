"""Pet-fox state store, HTTP contract and manifest/auth wiring."""

from __future__ import annotations

from datetime import datetime
import json
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from cuneifox.api.routers import pet as pet_router
from cuneifox.api.routers.auth import _learning_surface_for_path
from cuneifox.local import pet as pet_store
from cuneifox.modules import catalog
from cuneifox.services.path_service import PathService


@pytest.fixture
def pet_state_file(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    state_file = tmp_path / "cuneifox-pet.json"
    monkeypatch.setattr(pet_store, "_pet_file", lambda: state_file)
    return state_file


def _client() -> TestClient:
    app = FastAPI()
    app.include_router(pet_router.router, prefix="/api/cuneifox/pet")
    return TestClient(app)


def test_defaults_are_safe_and_reads_do_not_create_a_file(pet_state_file: Path) -> None:
    assert pet_store.get_pet_state() == {
        "schema_version": 1,
        "asleep": False,
        "updated_at": None,
    }
    assert not pet_state_file.exists()


def test_state_persists_only_the_sleep_flag_and_timestamp(
    pet_state_file: Path,
) -> None:
    saved = pet_store.set_pet_state(True)

    assert saved["asleep"] is True
    assert saved["schema_version"] == 1
    assert isinstance(saved["updated_at"], str)
    datetime.fromisoformat(saved["updated_at"].replace("Z", "+00:00"))
    assert pet_state_file.exists()

    raw = pet_state_file.read_text(encoding="utf-8")
    assert set(json.loads(raw)) == {
        "schema_version",
        "asleep",
        "updated_at",
    }
    assert pet_store.get_pet_state() == saved

    later = pet_store.set_pet_state(False)
    assert later["asleep"] is False
    assert later["updated_at"] >= saved["updated_at"]
    assert pet_store.get_pet_state() == later
    # Atomic writes leave no temp files beside the state file.
    assert [path.name for path in pet_state_file.parent.iterdir()] == [
        pet_state_file.name
    ]


def test_unreadable_state_falls_back_and_is_replaced_on_write(
    pet_state_file: Path,
) -> None:
    pet_state_file.write_text("{not json", encoding="utf-8")

    assert pet_store.get_pet_state() == {
        "schema_version": 1,
        "asleep": False,
        "updated_at": None,
    }
    assert pet_store.set_pet_state(True)["asleep"] is True
    assert pet_store.get_pet_state()["asleep"] is True


def test_non_boolean_sleep_flag_is_rejected(pet_state_file: Path) -> None:
    with pytest.raises(TypeError):
        pet_store.set_pet_state("yes")  # type: ignore[arg-type]
    assert not pet_state_file.exists()


def test_state_file_uses_the_account_settings_directory(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    service = PathService(workspace_root=tmp_path / "data")
    monkeypatch.setattr(pet_store, "get_path_service", lambda: service)

    assert pet_store._pet_file() == (
        tmp_path / "data" / "user" / "settings" / "cuneifox-pet.json"
    )


def test_get_and_put_endpoint(pet_state_file: Path) -> None:
    client = _client()

    initial = client.get("/api/cuneifox/pet")
    assert initial.status_code == 200
    assert initial.headers["cache-control"] == "no-store"
    assert initial.json() == {
        "schema_version": 1,
        "asleep": False,
        "updated_at": None,
    }
    assert not pet_state_file.exists()

    saved = client.put("/api/cuneifox/pet", json={"asleep": True})
    assert saved.status_code == 200
    assert saved.headers["cache-control"] == "no-store"
    body = saved.json()
    assert body["asleep"] is True
    assert isinstance(body["updated_at"], str)

    reread = client.get("/api/cuneifox/pet")
    assert reread.status_code == 200
    assert reread.json() == body

    woke = client.put("/api/cuneifox/pet", json={"asleep": False})
    assert woke.status_code == 200
    assert woke.json()["asleep"] is False
    assert client.get("/api/cuneifox/pet").json()["asleep"] is False


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"asleep": "true"},
        {"asleep": 1},
        {"asleep": True, "extra": "nope"},
    ],
)
def test_put_endpoint_rejects_non_contract_payloads(
    pet_state_file: Path, payload: dict[str, object]
) -> None:
    response = _client().put("/api/cuneifox/pet", json=payload)
    assert response.status_code == 422
    assert not pet_state_file.exists()


def test_server_manifest_mounts_the_pet_router_with_learning_auth() -> None:
    rows = [
        row
        for row in catalog.manifests()["server"]["routes"]
        if row["reference"] == "cuneifox.api.routers.pet:router"
    ]
    assert len(rows) == 1
    assert rows[0]["options"]["prefix"] == "/api/cuneifox/pet"
    assert rows[0]["auth"] == "learning"
    assert rows[0]["order"] == 847


def test_existing_learner_surface_mapping_covers_the_pet_path() -> None:
    assert _learning_surface_for_path("/api/cuneifox/pet") == "chat"
    assert _learning_surface_for_path("/api/cuneifox/pet", "PUT") == "chat"
    assert _learning_surface_for_path("/api/cuneifox/pet/extra", "GET") == "chat"
