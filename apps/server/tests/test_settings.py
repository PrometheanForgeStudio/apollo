from fastapi.testclient import TestClient


def test_system_settings_are_kept(admin: TestClient) -> None:
    assert admin.get("/api/settings/system").json() == {"terminal_enabled": True}
    res = admin.put("/api/settings/system", json={"terminal_enabled": False})
    assert res.status_code == 200
    assert admin.get("/api/settings/system").json() == {"terminal_enabled": False}


def test_appearance_is_kept(admin: TestClient) -> None:
    assert admin.put("/api/settings/appearance", json={"mode": "dark"}).status_code == 200
    assert admin.get("/api/settings/appearance").json()["mode"] == "dark"


def test_ai_settings_are_kept(admin: TestClient) -> None:
    body = {**admin.get("/api/settings/ai").json(), "memory_enabled": False}
    assert admin.put("/api/settings/ai", json=body).status_code == 200
    assert admin.get("/api/settings/ai").json() == body
