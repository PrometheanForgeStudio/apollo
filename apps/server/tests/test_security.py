from pathlib import Path

from conftest import add_user
from fastapi.testclient import TestClient

from prometheus.config import Settings
from prometheus.main import create_app


def test_answers_carry_the_security_headers(anon: TestClient) -> None:
    headers = anon.get("/api/auth/status").headers
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["x-frame-options"] == "SAMEORIGIN"
    assert headers["referrer-policy"] == "same-origin"


def test_large_anonymous_json_is_refused(anon: TestClient) -> None:
    res = anon.post("/api/auth/login", json={"username": "a" * 70_000, "password": "x"})
    assert res.status_code == 413
    # The same without a declared length.
    chunks = iter([b'{"username": "', b"a" * 70_000, b'"}'])
    res = anon.post("/api/auth/login", content=chunks, headers={"Content-Type": "application/json"})
    assert res.status_code == 413


def test_api_docs_are_for_admins(admin: TestClient) -> None:
    user = add_user(admin)
    anon = TestClient(admin.app)
    for url in ("/api/docs", "/api/openapi.json"):
        assert anon.get(url).status_code == 401
        assert user.get(url).status_code == 403
        assert admin.get(url).status_code == 200
    for url in ("/docs", "/redoc", "/openapi.json"):
        assert anon.get(url).status_code == 404


def test_the_built_ui_is_served_beside_the_api(tmp_path: Path) -> None:
    web = tmp_path / "web"
    web.mkdir()
    (web / "index.html").write_text("<h1>the app</h1>")
    client = TestClient(create_app(Settings(data_dir=tmp_path / "data", web_dir=web)))
    page = client.get("/")
    assert "the app" in page.text and page.headers["x-frame-options"] == "SAMEORIGIN"
    assert client.get("/api/auth/status").json()["setup_required"] is True
