"""An MCP server this app installed: every agent gets it, and is not asked about it."""

import asyncio
import contextlib
import dataclasses
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from pydantic_ai import ModelRetry

from prometheus.assistant import external, knowledge
from prometheus.studio import blender_mcp
from prometheus.studio.tools import TOOLS
from prometheus.tooling import LocalMcp, ToolContext

SERVER = LocalMcp("blender", "/x/blender-mcp", ("execute_blender_code",), "note")


def test_an_external_agent_is_given_the_server_and_not_asked(monkeypatch, tmp_path) -> None:
    given: dict = {}

    class Stop(Exception):
        pass

    async def opened(self, connection, can, cwd, servers):
        given["servers"] = servers
        given["tools"] = self._app_tools
        raise Stop

    class Connected:
        async def __aenter__(self):
            can = type("Can", (), {"mcp_capabilities": None})()
            return None, type("Hello", (), {"agent_capabilities": can})()

        async def __aexit__(self, *error):
            return False

    monkeypatch.setattr(external.Reply, "_open", opened)
    monkeypatch.setattr(external, "_connect", lambda *a: Connected())
    agent = external.Agent("p", "Agent", "agent", "default", local_mcp=(SERVER,))
    reply = external.Reply(
        agent=agent,
        context=external.ToolContext(None, 1, "admin", tmp_path),
        conversation_id="c",
        before=[],
        prompt="go",
        emit=lambda *a: None,
    )
    with contextlib.suppress(Stop):
        asyncio.run(reply.run())
    [server] = given["servers"]
    assert (server.name, server.command) == ("blender", SERVER.command)
    assert "mcp__blender__execute_blender_code" in given["tools"]


def _skill(data_dir, name: str, header: str, body: str = "Use it.") -> None:
    folder = knowledge.own_skills(data_dir) / name
    folder.mkdir(parents=True)
    (folder / "SKILL.md").write_text(f"---\nname: {name}\n{header}\n---\n{body}\n", "utf-8")


@pytest.mark.parametrize(
    ("header", "needs"),
    [
        ("allowed-tools: Read, mcp__blender__execute_blender_code", True),
        ("allowed-tools: [Bash, mcp__Blender__execute_blender_code]", True),
        ("allowed-tools:\n  - Read\n  - mcp__blender__*\nlicence: MIT", True),
        ("allowed-tools:\n- mcp__Blender__get_objects_summary", True),
        ("description: Not YAML: really\nallowed-tools: mcp__blender__x", True),
        ("allowed-tools: Read, mcp__godot__run", False),
        ("description: talks about mcp__blender__execute_blender_code", False),
        ("allowed-tools: Read\ndescription: mcp__blender__x", False),
    ],
)
def test_which_skills_need_blender(tmp_path, header: str, needs: bool) -> None:
    _skill(tmp_path, "kiln", header)
    assert blender_mcp._names_blender(knowledge.own_skills(tmp_path) / "kiln") is needs


def test_the_server_is_offered_only_while_a_skill_needs_it(
    app, admin: TestClient, monkeypatch
) -> None:
    data_dir = app.state.settings.data_dir
    found = {"installed": True, "command": SERVER.command, "tools": list(SERVER.tools)}
    monkeypatch.setattr(blender_mcp, "run_json", lambda *a, **k: found)
    ctx = SimpleNamespace(deps=ToolContext(app.state.db.engine, 1, "admin", data_dir))
    tool = next(t for t in TOOLS if t.name == "open_blender")

    # None of the app's own skills asks for it.
    assert blender_mcp.local_mcp(data_dir) == []
    assert tool.prepare(ctx, tool.tool_def) is None
    with pytest.raises(ModelRetry, match="run_build_script"):
        tool.function(ctx)

    _skill(data_dir, "kiln", "allowed-tools: mcp__blender__execute_blender_code")
    offered = [dataclasses.replace(SERVER, note=blender_mcp.NOTE)]
    assert blender_mcp.local_mcp(data_dir) == offered
    assert tool.prepare(ctx, tool.tool_def) is not None
    found["installed"] = False
    assert blender_mcp.local_mcp(data_dir) == []
    found["installed"] = True

    settings = admin.get("/api/settings/ai").json() | {"disabled_skills": ["kiln"]}
    assert admin.put("/api/settings/ai", json=settings).is_success
    assert blender_mcp.local_mcp(data_dir) == []
    assert tool.prepare(ctx, tool.tool_def) is None
