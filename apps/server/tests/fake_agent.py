"""A minimal ACP agent for the tests: it asks before "writing" and reports what it was told."""

import asyncio
import json
import os

import acp
from acp import schema


class Fake(acp.Agent):
    def on_connect(self, conn):
        self.client = conn

    async def initialize(self, protocol_version, client_capabilities=None, **_):
        elicitation = getattr(client_capabilities, "elicitation", None)
        self.asks = elicitation is not None and elicitation.form is not None
        return schema.InitializeResponse(
            protocol_version=protocol_version,
            agent_capabilities=schema.AgentCapabilities(
                load_session=True, mcp_capabilities=schema.McpCapabilities(http=True)
            ),
        )

    async def new_session(self, cwd, **_):
        return schema.NewSessionResponse(session_id="fresh", config_options=self._options())

    async def load_session(self, cwd, session_id, **_):
        await self._say(session_id, "replayed history")  # must not show up again
        return schema.LoadSessionResponse(config_options=self._options())

    async def set_config_option(self, config_id, session_id, value, **_):
        return schema.SetSessionConfigOptionResponse(config_options=self._options())

    def _options(self):
        choices = [schema.SessionConfigSelectOption(name="Small", value="small")]
        return [
            schema.SessionConfigOptionSelect(
                type="select",
                id="model",
                name="Model",
                category="model",
                current_value="small",
                options=choices,
            )
        ]

    async def _say(self, session_id, text):
        chunk = schema.AgentMessageChunk(
            session_update="agent_message_chunk",
            content=schema.TextContentBlock(type="text", text=text),
        )
        await self.client.session_update(session_id=session_id, update=chunk)

    async def _ask(self, session_id, name):
        await self.client.session_update(
            session_id=session_id,
            update=schema.ToolCallStart(
                session_update="tool_call",
                tool_call_id="m1",
                title=name,
                name=name,
                status="pending",
            ),
        )
        answer = await self.client.request_permission(
            session_id=session_id,
            tool_call=schema.ToolCallUpdate(tool_call_id="m1"),
            options=[schema.PermissionOption(option_id="y", name="Allow", kind="allow_once")],
        )
        return getattr(answer.outcome, "option_id", None) == "y"

    async def prompt(self, session_id, prompt, **_):
        text = prompt[0].text
        asked = text.rsplit("\n", 1)[-1]
        if asked == "waits":  # how long it was told a tool may take
            names = ("MCP_TOOL_TIMEOUT", "CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT")
            await self._say(session_id, " ".join(os.environ.get(n, "unset") for n in names))
        elif asked == "plan":  # its own steps, and a command that prints as it runs
            entry = schema.PlanEntry(content="Look", priority="low", status="in_progress")
            for update in (
                schema.AgentPlanUpdate(session_update="plan", entries=[entry]),
                schema.ToolCallStart(
                    session_update="tool_call",
                    tool_call_id="r1",
                    title="run",
                    kind="execute",
                    raw_input={"command": "make"},
                ),
                *(
                    schema.ToolCallProgress(
                        session_update="tool_call_update",
                        tool_call_id="r1",
                        status=status,
                        content=[
                            schema.ContentToolCallContent(
                                type="content",
                                content=schema.TextContentBlock(type="text", text=said),
                            )
                        ],
                    )
                    for status, said in (("in_progress", "building"), ("completed", "built"))
                ),
            ):
                await self.client.session_update(session_id=session_id, update=update)
        elif asked == "look":  # a tool that answers with a picture, as view_model does
            for update in (
                schema.ToolCallStart(
                    session_update="tool_call", tool_call_id="v1", title="view_model"
                ),
                schema.ToolCallProgress(
                    session_update="tool_call_update",
                    tool_call_id="v1",
                    status="completed",
                    content=[
                        schema.ContentToolCallContent(type="content", content=block)
                        for block in (
                            schema.TextContentBlock(type="text", text="crate v0001"),
                            schema.ImageContentBlock(
                                type="image", data="aGk=", mime_type="image/png"
                            ),
                        )
                    ],
                ),
            ):
                await self.client.session_update(session_id=session_id, update=update)
        elif asked in ("question", "tool question"):  # the shapes omp and OpenCode send
            own = asked == "tool question"  # OpenCode: through its own tool, named later
            if own:
                await self.client.session_update(
                    session_id=session_id,
                    update=schema.ToolCallStart(
                        session_update="tool_call",
                        tool_call_id="q-call",
                        title="question",
                        status="pending",
                        raw_input={},
                    ),
                )
                await self.client.session_update(
                    session_id=session_id,
                    update=schema.ToolCallProgress(
                        session_update="tool_call_update",
                        tool_call_id="q-call",
                        status="in_progress",
                        raw_input={"questions": [{"question": "Which colour?"}]},
                    ),
                )
            if not self.asks:
                await self._say(session_id, "Cannot ask.")
                return schema.PromptResponse(stop_reason="end_turn")
            colours = [{"const": "r", "title": "Red"}, {"const": "g", "title": "Green"}]
            form = schema.ElicitationFormSessionMode(
                session_id=session_id,
                tool_call_id="q-call" if own else None,
                requested_schema=schema.ElicitationSchema.model_validate(
                    {
                        "type": "object",
                        "properties": {
                            "q0": {
                                "type": "string",
                                "title": "Which colour?",
                                "description": "Colour",
                                "oneOf": colours,
                            },
                            "q0__other": {"type": "string", "title": "Other (type your own)"},
                            "q1": {
                                "type": "array",
                                "title": "Which parts?",
                                "items": {"anyOf": [{"const": "lid", "title": "Lid"}]},
                            },
                            "q2": {"type": "integer", "title": "How many?"},
                        },
                    }
                ),
            )
            answer = await self.client.create_elicitation(message="Answer 3", mode=form)
            got = getattr(answer, "content", None)
            if own:
                await self.client.session_update(
                    session_id=session_id,
                    update=schema.ToolCallProgress(
                        session_update="tool_call_update",
                        tool_call_id="q-call",
                        status="completed",
                    ),
                )
            await self._say(session_id, json.dumps([answer.action, got], sort_keys=True))
        elif asked == "late input":
            await self.client.session_update(
                session_id=session_id,
                update=schema.ToolCallStart(
                    session_update="tool_call",
                    tool_call_id="late",
                    title="execute",
                    status="pending",
                    raw_input={},
                ),
            )
            await self.client.session_update(
                session_id=session_id,
                update=schema.ToolCallProgress(
                    session_update="tool_call_update",
                    tool_call_id="late",
                    status="completed",
                    raw_input={"path": "a.txt"},
                ),
            )
        elif asked.startswith("call "):  # "call <tool name>": asks to use it
            allowed = await self._ask(session_id, asked.removeprefix("call "))
            await self._say(session_id, "Used it." if allowed else "Left it.")
        elif "write" in text.rsplit("\n", 1)[-1]:
            await self.client.session_update(
                session_id=session_id,
                update=schema.ToolCallStart(
                    session_update="tool_call",
                    tool_call_id="c1",
                    title="write: a.txt",
                    kind="edit",
                    status="pending",
                    raw_input={"path": "a.txt"},
                ),
            )
            answer = await self.client.request_permission(
                session_id=session_id,
                tool_call=schema.ToolCallUpdate(tool_call_id="c1"),
                options=[
                    schema.PermissionOption(option_id="y", name="Allow", kind="allow_once"),
                    schema.PermissionOption(option_id="n", name="Reject", kind="reject_once"),
                ],
            )
            allowed = getattr(answer.outcome, "option_id", None) == "y"
            await self.client.session_update(
                session_id=session_id,
                update=schema.ToolCallProgress(
                    session_update="tool_call_update",
                    tool_call_id="c1",
                    status="completed" if allowed else "failed",
                ),
            )
            await self._say(session_id, "Wrote it." if allowed else "Left it.")
        else:
            earlier = "with history" if "so far" in text else "plain"
            await self._say(session_id, f"{session_id} {earlier}")
        return schema.PromptResponse(stop_reason="end_turn")


asyncio.run(acp.run_agent(Fake(), use_unstable_protocol=True))
