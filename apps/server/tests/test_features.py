from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from prometheus import features
from prometheus.config import Settings
from prometheus.identity import APP
from prometheus.main import create_app


def test_app_json_names_real_features() -> None:
    assert set(APP.features) <= set(features.available())


def test_a_feature_that_is_off_has_no_routes(tmp_path: Path) -> None:
    app = create_app(Settings(data_dir=tmp_path / "data"), enabled=[])
    paths = app.openapi()["paths"]
    assert "/api/users" in paths
    off = ("/api/ai", "/api/settings/update", "/api/settings/ai")
    assert not [p for p in paths if p.startswith(off)]
    with TestClient(app) as client:
        assert client.get("/api/ai/providers").status_code == 404


def test_unknown_feature(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="nope"):
        create_app(Settings(data_dir=tmp_path / "data"), enabled=["nope"])
