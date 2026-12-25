from conftest import ADMIN, add_user, user_id
from fastapi.testclient import TestClient


def actions(admin: TestClient) -> list[tuple[str, str, str | None]]:
    rows = admin.get("/api/audit").json()
    return [(r["username"], r["action"], r["target"]) for r in reversed(rows)]


def test_account_changes_are_recorded(admin: TestClient) -> None:
    add_user(admin)
    alice = user_id(admin, "alice")
    admin.patch(f"/api/users/{alice}", json={"is_admin": True})
    admin.patch(f"/api/users/{alice}", json={"password": "a brand new password"})
    admin.delete(f"/api/users/{alice}")
    assert actions(admin) == [
        ("admin", "auth.setup", None),
        ("admin", "user.create", "alice"),
        ("alice", "auth.login", None),
        ("admin", "user.make_admin", "alice"),
        ("admin", "user.password_reset", "alice"),
        ("admin", "user.delete", "alice"),
    ]


def test_provider_integration_and_settings_changes_are_recorded(admin: TestClient) -> None:
    provider = {"kind": "openai", "name": "Work", "values": {"api_key": "sk-test"}}
    pid = admin.post("/api/ai/providers", json=provider).json()["id"]
    admin.put(f"/api/ai/providers/{pid}", json={"name": "Home", "values": {}})
    admin.delete(f"/api/ai/providers/{pid}")
    integration = {
        "id": "git",
        "kind": "mcp-git",
        "name": "Git",
        "transport": {"type": "stdio", "command": "x"},
    }
    admin.post("/api/ai/integrations", json=integration)
    admin.put("/api/ai/integrations/git", json=integration)
    admin.delete("/api/ai/integrations/git")
    admin.put("/api/settings/system", json={"terminal_enabled": False})
    admin.put("/api/settings/ai", json={})
    assert [a[1:] for a in actions(admin)[1:]] == [
        ("ai.provider.create", "Work"),
        ("ai.provider.update", "Home"),
        ("ai.provider.delete", "Home"),
        ("ai.integration.create", "Git"),
        ("ai.integration.update", "Git"),
        ("ai.integration.delete", "Git"),
        ("settings.system", None),
        ("settings.ai", None),
    ]
    text = admin.get("/api/audit").text
    assert "sk-test" not in text and ADMIN["password"] not in text


def test_times_say_they_are_utc(admin: TestClient) -> None:
    assert admin.get("/api/audit").json()[0]["at"].endswith("Z")
