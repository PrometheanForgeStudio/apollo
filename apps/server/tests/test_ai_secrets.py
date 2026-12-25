import sqlite3
from pathlib import Path

from fastapi.testclient import TestClient

from prometheus.config import Settings
from prometheus.identity import APP
from prometheus.main import create_app

KEY = "sk-test-not-a-real-key"
BASE = "https://example.test/v1"


def stored(tmp_path: Path, table: str) -> str | None:
    with sqlite3.connect(tmp_path / "data" / f"{APP.slug}.db") as db:
        return db.execute(f"select secrets from {table}").fetchone()[0]


def add_provider(admin: TestClient) -> dict:
    body = {"kind": "openai", "name": "Work", "values": {"api_key": KEY, "base_url": BASE}}
    res = admin.post("/api/ai/providers", json=body)
    assert res.status_code == 201, res.text
    return res.json()


def test_provider_key_is_encrypted_and_never_returned(admin: TestClient, tmp_path: Path) -> None:
    created = add_provider(admin)
    assert created["values"] == {"base_url": BASE}
    assert created["secrets_set"] == ["api_key"]
    assert KEY not in stored(tmp_path, "ai_providers")
    for url in ("/api/ai/providers", f"/api/ai/providers/{created['id']}"):
        assert KEY not in admin.get(url).text


def test_editing_without_a_key_keeps_it(admin: TestClient, tmp_path: Path) -> None:
    url = f"/api/ai/providers/{add_provider(admin)['id']}"
    before = admin.app.state.secret_box.decrypt(stored(tmp_path, "ai_providers"))
    res = admin.put(url, json={"name": "Home", "values": {"api_key": "", "base_url": ""}})
    assert res.status_code == 200, res.text
    assert (res.json()["name"], res.json()["values"]) == ("Home", {})
    assert admin.app.state.secret_box.decrypt(stored(tmp_path, "ai_providers")) == before


def test_provider_fields_are_checked(admin: TestClient) -> None:
    def post(kind: str, values: dict) -> int:
        body = {"kind": kind, "name": "n", "values": values}
        return admin.post("/api/ai/providers", json=body).status_code

    assert post("nope", {}) == 422
    assert post("openai", {}) == 422
    assert post("openai", {"api_key": KEY, "extra": "x"}) == 422


def test_integration_token_is_encrypted_and_kept(admin: TestClient, tmp_path: Path) -> None:
    body = {
        "id": "git",
        "kind": "mcp-git",
        "name": "Git",
        "transport": {"type": "http", "url": BASE},
        "token_header": "Authorization",
        "token": KEY,
    }
    res = admin.post("/api/ai/integrations", json=body)
    assert res.status_code == 201, res.text
    assert res.json()["secrets_set"] == ["token"]
    sealed = stored(tmp_path, "ai_integrations")
    assert KEY not in sealed and KEY not in res.text
    del body["token"]
    assert admin.put("/api/ai/integrations/git", json=body).json()["secrets_set"] == ["token"]
    assert stored(tmp_path, "ai_integrations") == sealed


def test_plaintext_secrets_are_encrypted_on_start(admin: TestClient, tmp_path: Path) -> None:
    add_provider(admin)
    with sqlite3.connect(tmp_path / "data" / f"{APP.slug}.db") as db:
        db.execute("update ai_providers set secrets = ?", (KEY,))
    create_app(Settings(data_dir=tmp_path / "data"))
    sealed = stored(tmp_path, "ai_providers")
    assert KEY not in sealed
    assert admin.app.state.secret_box.decrypt(sealed) == f'{{"api_key": "{KEY}"}}'
    create_app(Settings(data_dir=tmp_path / "data"))
    assert stored(tmp_path, "ai_providers") == sealed
