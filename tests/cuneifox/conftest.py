"""Isolated account paths for Cuneifox Core tests."""

from __future__ import annotations

from pathlib import Path

import pytest


@pytest.fixture
def cuneifox_paths(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """Redirect Cuneifox settings, metrics and user manifests into tmp_path."""

    from cuneifox.local import metrics, registry, settings

    settings_file = tmp_path / "cuneifox.json"
    metrics_file = tmp_path / "cuneifox-metrics.json"
    monkeypatch.setattr(settings, "_settings_file", lambda: settings_file)
    monkeypatch.setattr(metrics, "_metrics_file", lambda: metrics_file)
    monkeypatch.setattr(registry, "_user_extensions_dir", lambda: tmp_path / "extensions")
    return tmp_path
