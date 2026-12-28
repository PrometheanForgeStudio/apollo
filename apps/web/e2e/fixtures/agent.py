"""A scripted agent speaking the Agent Client Protocol, standing in for omp, Claude Code and the
rest. It takes the steps a test registered for the `[[key]]` in the last message and really does
them: it asks permission, writes files in the folder it was started in and calls Apollo's tools
over the MCP endpoint it was given. It decides nothing.

Run as: python agent.py <model server url>
"""

import asyncio
import json
import re
import sys
import urllib.request
from pathlib import Path

import acp
from acp import schema

SCRIPTS = sys.argv[1]


def post(url: str, body: dict, headers: dict) -> str:
    request = urllib.request.Request(
        url,
        data=json.dumps(body).encode(),
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            **headers,
        },
    )
    with urllib.request.urlopen(request, timeout=600) as answer:
        return answer.read().decode()


class Scripted(acp.Agent):
    def __init__(self) -> None:
        self.cwd = Path.cwd()
        self.mcp: tuple[str, dict] | None = None
        self.calls = 0

    def on_connect(self, conn):
        self.client = conn

    async def initialize(self, protocol_version, client_capabilities=None, **_):
        return schema.InitializeResponse(
            protocol_version=protocol_version,
            agent_capabilities=schema.AgentCapabilities(
                load_session=True, mcp_capabilities=schema.McpCapabilities(http=True)
            ),
        )

    def _start(self, cwd, mcp_servers) -> None:
        self.cwd = Path(cwd)
        for server in mcp_servers or []:
            if getattr(server, "url", None):
                self.mcp = (server.url, {h.name: h.value for h in server.headers})

    async def new_session(self, cwd, mcp_servers=None, **_):
        self._start(cwd, mcp_servers)
        return schema.NewSessionResponse(session_id="scripted", config_options=[])

    async def load_session(self, cwd, session_id, mcp_servers=None, **_):
        self._start(cwd, mcp_servers)
        return schema.LoadSessionResponse(config_options=[])

    async def _send(self, session_id, update) -> None:
        await self.client.session_update(session_id=session_id, update=update)

    async def _say(self, session_id, text: str) -> None:
        await self._send(
            session_id,
            schema.AgentMessageChunk(
                session_update="agent_message_chunk",
                content=schema.TextContentBlock(type="text", text=text),
            ),
        )

    async def _done(self, session_id, call: str, ok: bool, text: str) -> None:
        await self._send(
            session_id,
            schema.ToolCallProgress(
                session_update="tool_call_update",
                tool_call_id=call,
                status="completed" if ok else "failed",
                content=[
                    schema.ContentToolCallContent(
                        type="content", content=schema.TextContentBlock(type="text", text=text)
                    )
                ],
            ),
        )

    async def _begin(self, session_id, title: str, kind: str, given: dict) -> str:
        self.calls += 1
        call = f"s{self.calls}"
        await self._send(
            session_id,
            schema.ToolCallStart(
                session_update="tool_call",
                tool_call_id=call,
                title=title,
                kind=kind,
                status="pending",
                raw_input=given,
            ),
        )
        return call

    async def _write(self, session_id, path: str, text: str) -> str:
        call = await self._begin(session_id, f"write: {path}", "edit", {"path": path})
        answer = await self.client.request_permission(
            session_id=session_id,
            tool_call=schema.ToolCallUpdate(tool_call_id=call),
            options=[
                schema.PermissionOption(option_id="y", name="Allow", kind="allow_once"),
                schema.PermissionOption(option_id="n", name="Reject", kind="reject_once"),
            ],
        )
        if getattr(answer.outcome, "option_id", None) != "y":
            await self._done(session_id, call, False, "Rejected.")
            return f"Left {path} alone."
        target = self.cwd / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, "utf-8")
        await self._done(session_id, call, True, "Written.")
        return f"Wrote {path}."

    async def _tool(self, session_id, name: str, args: dict) -> str:
        if not self.mcp:
            return "Apollo gave me no tools."
        url, headers = self.mcp
        call = await self._begin(session_id, f"apollo_{name}", "other", args)
        body = {
            "jsonrpc": "2.0",
            "id": self.calls,
            "method": "tools/call",
            "params": {"name": name, "arguments": args},
        }
        # Blocks while Apollo's approval card waits for the person.
        answer = json.loads(await asyncio.to_thread(post, url, body, headers))
        result = answer.get("result") or {"isError": True, "content": []}
        said = "\n".join(c.get("text", "") for c in result["content"]) or json.dumps(answer)
        ok = not result.get("isError")
        await self._done(session_id, call, ok, said)
        return f"{name}: {'ok' if ok else said}"

    async def _ask(self, session_id, question: str, options: list[str]) -> str:
        form = schema.ElicitationFormSessionMode(
            session_id=session_id,
            requested_schema=schema.ElicitationSchema.model_validate(
                {
                    "type": "object",
                    "properties": {
                        "q0": {
                            "type": "string",
                            "title": question,
                            "description": "Question",
                            "oneOf": [{"const": o, "title": o} for o in options],
                        }
                    },
                }
            ),
        )
        answer = await self.client.create_elicitation(message=question, mode=form)
        return f"You answered: {(getattr(answer, 'content', None) or {}).get('q0', 'nothing')}"

    async def prompt(self, session_id, prompt, **_):
        keys = re.findall(r"\[\[([\w-]+)\]\]", prompt[0].text)
        steps = []
        if keys:
            with urllib.request.urlopen(f"{SCRIPTS}/scripts/{keys[-1]}", timeout=30) as answer:
                steps = json.load(answer)
        for step in steps or [{"say": "OK."}]:
            if "say" in step:
                await self._say(session_id, step["say"])
            elif "write" in step:
                await self._say(session_id, await self._write(session_id, step["write"], step["text"]) + "\n\n")
            elif "ask" in step:
                await self._say(session_id, await self._ask(session_id, step["ask"], step["options"]) + "\n\n")
            else:
                said = await self._tool(session_id, step["tool"], step.get("args", {}))
                await self._say(session_id, said + "\n\n")
        return schema.PromptResponse(stop_reason="end_turn")


asyncio.run(acp.run_agent(Scripted(), use_unstable_protocol=True))
