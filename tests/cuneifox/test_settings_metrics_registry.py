"""Persisted Cuneifox settings, local-first metrics and extension registry."""

from __future__ import annotations

import json

import pytest

from cuneifox.local import metrics, registry, settings


def test_defaults_enable_local_tools_and_keep_ai_planner_off(cuneifox_paths) -> None:
    assert settings.get_settings() == {
        "schema_version": 1,
        "tools": {"calculator": True, "clock": True, "unit_converter": True},
        "search": {"ai_planner": False},
        "titles": {"local_first": True},
    }
    assert settings.ai_planner_enabled() is False
    assert settings.local_titles_enabled() is True
    assert not (cuneifox_paths / "cuneifox.json").exists()


def test_tool_toggle_persists_without_touching_other_settings(cuneifox_paths) -> None:
    settings_file = cuneifox_paths / "cuneifox.json"
    settings_file.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "tools": {"calculator": True},
                "search": {"ai_planner": False, "future_key": "keep"},
                "custom": {"keep": True},
            }
        ),
        encoding="utf-8",
    )
    interface_file = cuneifox_paths / "interface.json"
    system_file = cuneifox_paths / "system.json"
    interface_file.write_text('{"theme":"everforest-dark"}', encoding="utf-8")
    system_file.write_text('{"language":"en"}', encoding="utf-8")

    updated = settings.set_tool_enabled("calculator", False)
    assert updated["tools"]["calculator"] is False
    assert settings.is_tool_enabled("calculator") is False
    assert settings.is_tool_enabled("clock") is True

    stored = json.loads(settings_file.read_text(encoding="utf-8"))
    assert stored["tools"]["calculator"] is False
    assert stored["custom"] == {"keep": True}
    assert stored["search"]["future_key"] == "keep"
    assert interface_file.read_text(encoding="utf-8") == '{"theme":"everforest-dark"}'
    assert system_file.read_text(encoding="utf-8") == '{"language":"en"}'

    with pytest.raises(KeyError):
        settings.set_tool_enabled("not-a-tool", False)
    with pytest.raises(TypeError):
        settings.set_tool_enabled("clock", "yes")  # type: ignore[arg-type]


def test_corrupt_settings_fall_back_to_defaults_and_rewrite(cuneifox_paths) -> None:
    settings_file = cuneifox_paths / "cuneifox.json"
    settings_file.write_text("{not valid json", encoding="utf-8")
    assert settings.ai_planner_enabled() is False
    assert settings.get_settings()["tools"]["calculator"] is True

    settings.set_ai_planner_enabled(True)
    assert settings.ai_planner_enabled() is True
    assert json.loads(settings_file.read_text(encoding="utf-8"))["search"]["ai_planner"] is True


def test_local_titles_toggle_persists_and_keeps_other_settings(cuneifox_paths) -> None:
    settings_file = cuneifox_paths / "cuneifox.json"
    settings_file.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "tools": {"calculator": False},
                "titles": {"local_first": True, "future_key": "keep"},
            }
        ),
        encoding="utf-8",
    )
    updated = settings.set_local_titles_enabled(False)
    assert updated["titles"] == {"local_first": False}
    assert settings.local_titles_enabled() is False
    assert settings.get_settings()["tools"]["calculator"] is False
    stored = json.loads(settings_file.read_text(encoding="utf-8"))
    assert stored["titles"] == {"local_first": False, "future_key": "keep"}
    with pytest.raises(TypeError):
        settings.set_local_titles_enabled("no")  # type: ignore[arg-type]


def test_metrics_count_local_answers_planner_bypasses_and_tool_runs(cuneifox_paths) -> None:
    initial = metrics.public_metrics()
    assert initial["ai_calls_avoided"] == 0
    assert initial["local_answers_served"] == 0
    assert not (cuneifox_paths / "cuneifox-metrics.json").exists()

    metrics.record_local_answer("calculator")
    metrics.record_planner_bypass()
    metrics.record_title_bypass()
    metrics.record_tool_run("clock")

    current = metrics.public_metrics()
    assert current["local_answers_served"] == 1
    assert current["search_planner_bypasses"] == 1
    assert current["title_model_bypasses"] == 1
    assert current["ai_calls_avoided"] == 3
    assert current["tool_runs"] == 2
    assert current["tool_runs_by_tool"] == {"calculator": 1, "clock": 1}
    assert current["last_local_answer_at"]
    assert current["last_planner_bypass_at"]
    assert current["last_title_bypass_at"]

    (cuneifox_paths / "cuneifox-metrics.json").write_text("not json", encoding="utf-8")
    assert metrics.public_metrics()["ai_calls_avoided"] == 0
    metrics.record_planner_bypass()
    assert metrics.public_metrics()["search_planner_bypasses"] == 1


def test_registry_lists_builtin_features_and_honest_togglability(cuneifox_paths) -> None:
    rows = registry.list_extensions()
    by_id = {row["id"]: row for row in rows}
    assert {
        "local-tools",
        "data-studio",
        "quiz-latex-reports",
        "theme-art",
        "fox-pet",
    } <= set(by_id)

    local_tools = by_id["local-tools"]
    assert local_tools["status"] == "installed"
    assert local_tools["wired"] is True
    assert local_tools["tools"] == ["calculator", "clock", "unit_converter"]
    assert local_tools["toggleable"] is False

    expectations = {
        "data-studio": "/data-studio",
        "quiz-latex-reports": "/quizzes",
        "theme-art": "/settings/appearance",
    }
    for extension_id, href in expectations.items():
        row = by_id[extension_id]
        assert row["href"] == href
        assert row["status"] == "link"
        assert row["wired"] is False
        assert row["link_only"] is True
        assert row["toggleable"] is False
        assert row["tools"] == []
    assert by_id["fox-pet"]["href"] is None
    assert by_id["fox-pet"]["toggleable"] is False


def test_registry_loads_safe_user_manifests_only_as_discovery(cuneifox_paths) -> None:
    user_dir = cuneifox_paths / "extensions"
    user_dir.mkdir()
    (user_dir / "my-feature.json").write_text(
        json.dumps(
            {
                "schema_version": 1,
                "id": "my-feature",
                "name": "My feature",
                "description": "A local discovery entry.",
                "kind": "feature",
                "href": "/my-feature",
                "wired": True,
                "installed": True,
                "toggleable": True,
                "tools": ["calculator"],
            }
        ),
        encoding="utf-8",
    )
    (user_dir / "broken.json").write_text("{not json", encoding="utf-8")
    (user_dir / "duplicate.json").write_text(
        json.dumps(
            {
                "schema_version": 1,
                "id": "data-studio",
                "name": "Duplicate",
                "description": "Should be skipped.",
            }
        ),
        encoding="utf-8",
    )
    (user_dir / "external.json").write_text(
        json.dumps(
            {
                "schema_version": 1,
                "id": "external",
                "name": "External",
                "description": "Non-internal links are rejected.",
                "href": "https://example.org/",
            }
        ),
        encoding="utf-8",
    )

    rows = registry.list_extensions()
    by_id = {row["id"]: row for row in rows}
    assert set(by_id) >= {"my-feature", "local-tools"}
    assert "broken" not in by_id
    assert "external" not in by_id
    assert by_id["data-studio"]["name"] == "Data Studio"

    user_row = by_id["my-feature"]
    assert user_row["source"] == "user"
    assert user_row["builtin"] is False
    assert user_row["href"] == "/my-feature"
    assert user_row["wired"] is False
    assert user_row["installed"] is False
    assert user_row["link_only"] is True
    assert user_row["toggleable"] is False
    assert user_row["tools"] == []
    assert all(row["toggleable"] is False for row in rows)
