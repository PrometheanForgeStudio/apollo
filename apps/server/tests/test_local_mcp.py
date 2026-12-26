"""The MCP server this app installed (Blender): every agent gets it, and is not asked about it."""

import asyncio
import contextlib
import dataclasses

from prometheus.assistant import external
from prometheus.studio import blender
from prometheus.tooling import LocalMcp

SERVER = LocalMcp("blender", "/x/blender-mcp", ("execute_blender_code",), "note")


def test_only_an_installed_server_is_offered(monkeypatch, tmp_path) -> None:
    found = {"installed": False, "command": "", "tools": []}
    monkeypatch.setattr(blender, "run_json", lambda *a, **k: found)
    assert blender.local_mcp(tmp_path) == []
    found.update(installed=True, command=SERVER.command, tools=list(SERVER.tools))
    assert blender.local_mcp(tmp_path) == [dataclasses.replace(SERVER, note=blender.NOTE)]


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
