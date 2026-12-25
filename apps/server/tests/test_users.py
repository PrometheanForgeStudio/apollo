from conftest import add_user, user_id
from fastapi.testclient import TestClient

PASSWORD = "another long password"


def test_admin_adds_lists_and_removes_users(admin: TestClient) -> None:
    add_user(admin, "alice")
    assert [(u["username"], u["is_admin"]) for u in admin.get("/api/users").json()] == [
        ("admin", True),
        ("alice", False),
    ]
    assert admin.delete(f"/api/users/{user_id(admin, 'alice')}").status_code == 204
    assert [u["username"] for u in admin.get("/api/users").json()] == ["admin"]


def test_new_user_rules(admin: TestClient) -> None:
    bob = {"username": "bob", "password": PASSWORD}
    assert admin.post("/api/users", json=bob).status_code == 201
    taken = admin.post("/api/users", json={**bob, "username": "BOB"})
    assert (taken.status_code, taken.json()["detail"]) == (409, "That username is taken")
    assert admin.post("/api/users", json={**bob, "username": "x"}).status_code == 422
    short = {"username": "carl", "password": "short"}
    assert admin.post("/api/users", json=short).status_code == 422


def test_the_last_admin_stays(admin: TestClient) -> None:
    me = user_id(admin, "admin")
    assert admin.patch(f"/api/users/{me}", json={"is_admin": False}).status_code == 409
    assert admin.delete(f"/api/users/{me}").status_code == 409
    add_user(admin, "second", is_admin=True)
    second = user_id(admin, "second")
    assert admin.patch(f"/api/users/{second}", json={"is_admin": False}).status_code == 200


def test_role_change_password_reset_and_removal_end_sessions(admin: TestClient) -> None:
    for name, change in (
        ("demoted", lambda url: admin.patch(url, json={"is_admin": False})),
        ("reset", lambda url: admin.patch(url, json={"password": "a brand new password"})),
        ("removed", admin.delete),
    ):
        client = add_user(admin, name, is_admin=True)
        assert client.get("/api/users").status_code == 200
        assert change(f"/api/users/{user_id(admin, name)}").is_success
        assert client.get("/api/users").status_code == 401, name


def test_unknown_user_and_empty_change(admin: TestClient) -> None:
    assert admin.delete("/api/users/999").status_code == 404
    me = user_id(admin, "admin")
    assert admin.patch(f"/api/users/{me}", json={}).status_code == 422
