import json

from conftest import add_user, user_id
from fastapi.testclient import TestClient

HEADERS = {"Accept": "application/json, text/event-stream"}


def token(admin: TestClient, **options: object) -> str:
    res = admin.post("/api/mcp/tokens", json={"name": "cli", **options})
    assert res.status_code == 201, res.text
    return res.json()["token"]


def rpc(client: TestClient, secret: str, method: str, **params: object):
    body = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
    # A fresh client: no cookie, only the token.
    plain = TestClient(client.app)
    plain.portal = client.portal
    return plain.post(
        "/api/mcp", json=body, headers={**HEADERS, "Authorization": f"Bearer {secret}"}
    )


def names(client: TestClient, secret: str) -> set[str]:
    return {t["name"] for t in rpc(client, secret, "tools/list").json()["result"]["tools"]}


def call(client: TestClient, secret: str, name: str, **arguments: object) -> dict:
    res = rpc(client, secret, "tools/call", name=name, arguments=arguments)
    return res.json()["result"]


def test_a_token_only_reads(admin: TestClient) -> None:
    secret = token(admin)
    assert "list_users" in names(admin, secret)
    assert not {"set_update_notice", "run_program"} & names(admin, secret)
    result = call(admin, secret, "list_users")
    assert json.loads(result["content"][0]["text"]) == [{"username": "admin", "is_admin": True}]
    # Nothing that needs approval in the chat can be run from outside it.
    assert call(admin, secret, "set_update_notice", enabled=True)["isError"]
    assert not admin.get("/api/settings/update").json()["enabled"]


def test_tokens_stop_working(admin: TestClient) -> None:
    assert rpc(admin, "wrong", "tools/list").status_code == 401
    bob = add_user(admin, "bob", is_admin=True)
    secret = token(bob)
    assert rpc(admin, secret, "tools/list").status_code == 200
    admin.patch(f"/api/users/{user_id(admin, 'bob')}", json={"is_admin": False})
    assert rpc(admin, secret, "tools/list").status_code == 401

    mine = token(admin)
    [row] = admin.get("/api/mcp/tokens").json()
    assert "token" not in row and "token_hash" not in row
    assert admin.delete(f"/api/mcp/tokens/{row['id']}").status_code == 204
    assert rpc(admin, mine, "tools/list").status_code == 401


def test_a_full_control_token_does_what_the_web_app_does(admin: TestClient) -> None:
    secret = token(admin, full_control=True)
    offered = names(admin, secret)
    assert {
        "create_asset",
        "delete_asset",
        "decide_gate",
        "run_asset",
        "start_command",
        "open_project",
        "cancel_run",
        "upload",
        "read_run_log",
        "createUser",
    } <= offered
    # Not signing in, not tokens, not streams that wait for a run or job to end.
    assert not {"createMcpToken", "stream_log", "streamJobEvents", "run_program"} & offered

    body = {"username": "carol", "password": "another long password", "is_admin": False}
    made = call(admin, secret, "createUser", body=body)
    assert not made.get("isError"), made
    assert [u["username"] for u in admin.get("/api/users").json()] == ["admin", "carol"]
    # The route's own checks still apply, and the call is on record.
    assert call(admin, secret, "createUser", body=body)["isError"]
    assert call(admin, secret, "createUser")["isError"]
    assert "mcp.call" in admin.get("/api/audit").text


def test_full_control_ends_with_admin_rights(admin: TestClient) -> None:
    bob = add_user(admin, "bob", is_admin=True)
    secret = token(bob, full_control=True)
    admin.patch(f"/api/users/{user_id(admin, 'bob')}", json={"is_admin": False})
    assert rpc(admin, secret, "tools/list").status_code == 401


def test_search_finds_only_tools_a_token_may_call(admin: TestClient) -> None:
    secret = token(admin)
    assert "search" in names(admin, secret)
    assert "list_users" in str(call(admin, secret, "search", query="accounts"))
    every = str(call(admin, secret, "search"))
    assert "list_audit_entries" in every
    assert "run_pipeline" not in every


def test_a_client_can_load_tools_on_demand(admin: TestClient) -> None:
    secret = token(admin)

    def ask(method: str, **params: object) -> dict:
        body = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
        plain = TestClient(admin.app)
        plain.portal = admin.portal
        headers = {**HEADERS, "Authorization": f"Bearer {secret}"}
        return plain.post("/api/mcp?load=on_demand", json=body, headers=headers).json()["result"]

    def use(tool: str, **arguments: object) -> dict:
        return ask("tools/call", name=tool, arguments=arguments)

    listed = {t["name"] for t in ask("tools/list")["tools"]}
    assert {"list_skills", "find_tools", "use_tool"} <= listed
    assert len(listed) < len(names(admin, secret))
    assert "check_model" not in listed and "check_model" in names(admin, secret)
    found = json.loads(use("find_tools", about="check a model")["content"][0]["text"])
    assert "check_model" in {t["name"] for t in found}
    assert all(t["input_schema"] for t in found)
    users = use("use_tool", name="list_users")
    assert json.loads(users["content"][0]["text"])[0]["username"] == "admin"
    # What the token may do is the same.
    assert use("use_tool", name="set_update_notice", arguments={"enabled": True})["isError"]
    assert not admin.get("/api/settings/update").json()["enabled"]
