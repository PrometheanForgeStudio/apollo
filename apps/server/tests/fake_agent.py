"""A minimal ACP agent for the tests: it asks before "writing" and reports what it was told."""

import asyncio

import acp
from acp import schema


class Fake(acp.Agent):
    def on_connect(self, conn):
        self.client = conn

    async def initialize(self, protocol_version, **_):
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
        if asked == "plan":  # its own steps, and a command that prints as it runs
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


asyncio.run(acp.run_agent(Fake()))
