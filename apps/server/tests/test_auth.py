from conftest import ADMIN
from fastapi.testclient import TestClient


def test_first_run_setup_then_closed(anon: TestClient) -> None:
    assert anon.get("/api/auth/status").json()["setup_required"] is True
    res = anon.post("/api/auth/setup", json=ADMIN)
    assert res.status_code == 201
    assert res.json()["user"]["is_admin"] is True
    assert anon.post("/api/auth/setup", json=ADMIN).status_code == 409


def test_wrong_password_is_refused_then_throttled(admin: TestClient) -> None:
    other = TestClient(admin.app)
    wrong = {**ADMIN, "password": "not the password"}
    codes = [other.post("/api/auth/login", json=wrong).status_code for _ in range(6)]
    assert codes == [401] * 5 + [429]


def test_writes_need_the_csrf_token(admin: TestClient) -> None:
    del admin.headers["X-CSRF-Token"]
    assert admin.put("/api/settings/appearance", json={}).status_code == 403


def test_logout_ends_the_session(admin: TestClient) -> None:
    assert admin.get("/api/settings/appearance").status_code == 200
    assert admin.post("/api/auth/logout").status_code == 204
    assert admin.get("/api/settings/appearance").status_code == 401


def test_other_origins_get_no_cors_access(admin: TestClient) -> None:
    res = admin.get("/api/auth/status", headers={"Origin": "http://localhost:9999"})
    assert "access-control-allow-origin" not in res.headers
