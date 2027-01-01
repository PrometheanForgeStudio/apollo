"""What a chat's own agent gets over MCP that other callers don't, and the admin's skills."""

import asyncio
import json
import sys
from pathlib import Path

from fastapi.testclient import TestClient
from sqlmodel import Session, select

from prometheus import mcp_server
from prometheus.assistant import integrations
from prometheus.db.models import AiIntegration, User

HEADERS = {"Accept": "application/json, text/event-stream"}


def user_id(admin: TestClient) -> int:
    with Session(admin.app.state.db.engine) as db:
        return db.exec(select(User)).one().id


def rpc(admin: TestClient, token: str, method: str, params: dict | None = None) -> dict:
    res = admin.post(
        "/api/mcp",
        headers={**HEADERS, "Authorization": f"Bearer {token}"},
        json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}},
    )
    assert res.status_code == 200, res.text
    return res.json()["result"]


def names(admin: TestClient, token: str) -> set[str]:
    return {t["name"] for t in rpc(admin, token, "tools/list")["tools"]}


def test_a_gated_tool_needs_a_bridge_and_a_yes(admin: TestClient) -> None:
    user = user_id(admin)
    asked: list[str] = []

    async def no(name: str, args: dict) -> bool:
        asked.append(name)
        return False

    with mcp_server.temporary_token(user) as token:
        assert "run_pipeline" not in names(admin, token)
    bridge = mcp_server.Bridge(no, frozenset({"run_pipeline", "publish_asset"}))
    with mcp_server.temporary_token(user, bridge) as token:
        assert {"run_pipeline", "publish_asset"} <= names(admin, token)
        call = {"name": "publish_asset", "arguments": {"asset_id": "a", "version": "1"}}
        said = rpc(admin, token, "tools/call", call)
        assert said["isError"] and "didn't approve" in said["content"][0]["text"]
    assert asked == ["publish_asset"]


def test_the_admins_skills_are_listed_and_read(admin: TestClient) -> None:
    user = user_id(admin)
    data = Path(admin.app.state.settings.data_dir)
    skill = data / "assistant" / "skills" / "house-style"
    skill.mkdir(parents=True)
    (skill / "SKILL.md").write_text("---\nname: house-style\ndescription: Ours.\n---\nUse slate.\n")
    with mcp_server.temporary_token(user) as token:
        listed = rpc(admin, token, "tools/call", {"name": "list_skills", "arguments": {}})
        assert "house-style" in listed["content"][0]["text"]
        read = {"name": "read_skill", "arguments": {"name": "house-style"}}
        assert "Use slate." in rpc(admin, token, "tools/call", read)["content"][0]["text"]
        out = {"name": "read_skill", "arguments": {"name": "house-style", "path": "../../x"}}
        assert rpc(admin, token, "tools/call", out)["isError"]


def test_the_admin_writes_switches_off_and_deletes_a_skill(admin: TestClient) -> None:
    body = {"description": "Our: style", "instructions": "Use slate."}
    assert admin.put("/api/ai/skills/house-style", json=body).status_code == 200
    assert admin.get("/api/ai/skills/house-style").json()["description"] == "Our: style"
    assert admin.put("/api/ai/skills/apollo-assets", json=body).status_code == 409
    assert admin.delete("/api/ai/skills/apollo-assets").status_code == 404
    assert admin.put("/api/ai/skills/..%2Fx", json=body).status_code in (404, 405, 422)

    off = admin.get("/api/settings/ai").json() | {"disabled_skills": ["house-style"]}
    assert admin.put("/api/settings/ai", json=off).status_code == 200
    with mcp_server.temporary_token(user_id(admin)) as token:
        listed = rpc(admin, token, "tools/call", {"name": "list_skills", "arguments": {}})
        assert "house-style" not in listed["content"][0]["text"]
        read = {"name": "read_skill", "arguments": {"name": "house-style"}}
        assert rpc(admin, token, "tools/call", read)["isError"]

    assert admin.delete("/api/ai/skills/house-style").status_code == 204
    assert "house-style" not in {s["name"] for s in admin.get("/api/ai/skills").json()}


def test_an_integrations_tool_runs_only_after_a_yes(admin: TestClient, tmp_path: Path) -> None:
    server = tmp_path / "echo.py"
    server.write_text(
        "from mcp.server.mcpserver import MCPServer\n"
        "app = MCPServer('echo')\n\n\n"
        "@app.tool()\n"
        "def echo(text: str) -> str:\n"
        "    return f'echo {text}'\n\n\n"
        "app.run()\n"
    )
    transport = json.dumps({"type": "stdio", "command": sys.executable, "args": [str(server)]})
    row = AiIntegration(id="mine", kind="mcp-custom", name="Mine", transport=transport)
    box = admin.app.state.secret_box
    remote, failed = asyncio.run(integrations.remote_tools([row], box))
    assert not failed and set(remote) == {"mine_echo"}
    answers = iter([False, True])

    async def ask(name: str, args: dict) -> bool:
        return next(answers)

    bridge = mcp_server.Bridge(ask, remote=remote)
    with mcp_server.temporary_token(user_id(admin), bridge) as token:
        assert "mine_echo" in names(admin, token)
        call = {"name": "mine_echo", "arguments": {"text": "hi"}}
        assert rpc(admin, token, "tools/call", call)["isError"]
        assert rpc(admin, token, "tools/call", call)["content"][0]["text"] == "echo hi"
