"""A reply written by another agent, over the Agent Client Protocol.

The agent is a program on the server, started for one reply and stopped after it. What it
says and does is kept in the chat's own message format, so the chat looks the same and can
be handed back to a model. Its next reply resumes its session; an agent that can't, or a
chat someone else answered in between, gets the earlier conversation as text.
"""

from __future__ import annotations

import asyncio
import base64
import contextlib
import json
import logging
import os
import re
import shlex
import shutil
import signal
import tempfile
import time
import uuid
from collections.abc import AsyncIterator, Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import acp
from acp import schema
from pydantic_ai.messages import (
    BinaryContent,
    ModelMessage,
    ModelRequest,
    ModelResponse,
    TextPart,
    ThinkingPart,
    ToolCallPart,
    ToolReturnPart,
    UserPromptPart,
)
from pydantic_ai_harness.ask_user import TOOL_NAME as QUESTION_TOOL
from sqlmodel import Session

from prometheus import __version__, audit, mcp_server, processes, workspace
from prometheus.assistant import harness, history, integrations, questions
from prometheus.assistant.providers import ProviderError
from prometheus.assistant.turns import Emit
from prometheus.crypto import SecretBox
from prometheus.db.models import AiIntegration
from prometheus.identity import APP
from prometheus.tooling import LocalMcp, ToolContext

log = logging.getLogger(__name__)

DEFAULT_MODEL = "default"
"""The model the agent is set up with."""
START_TIMEOUT = 90
REPLY_TIMEOUT = 1800
ANSWER_TIMEOUT = 600
"""How long a permission request waits for the admin before it is denied."""
_TOOL_WAIT = {
    name: str(REPLY_TIMEOUT * 1000)
    for name in ("MCP_TOOL_TIMEOUT", "CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT")
}
"""Claude Code gives up on a tool of this app after a minute, while an approval card waits or a
long task runs. These let a call take as long as the reply may. Other agents ignore them."""
LINE_LIMIT = 16 * 1024 * 1024
"""One protocol message; a long model list is far over asyncio's 64 KiB default."""
STORED_CHARS = 20_000
REPLAY_CHARS = 30_000
PICTURE_CHARS = 8_000_000
LISTED_FOR = 600
"""Seconds a model list is reused, because getting one starts the agent."""
OPENCODE_PLUGIN = Path(__file__).with_name("opencode_search.js")
OMP_SETTINGS = Path(__file__).with_name("omp_settings.yml")


def argv(command: str) -> list[str]:
    """The command as arguments, with the program found on the server. Raises ProviderError."""
    try:
        parts = shlex.split(command)
    except ValueError as exc:
        raise ProviderError(f"That isn't a command: {exc}") from exc
    if not parts:
        raise ProviderError("No command to start the agent with")
    program = shutil.which(parts[0])
    if program is None:
        raise ProviderError(f"“{parts[0]}” isn't installed on the server")
    return [program, *parts[1:]]


def own_settings(command: list[str]) -> list[str]:
    """oh-my-pi hides a server with more than a dozen tools behind a shell command. The model
    then has to find this app's tools, every call asks the admin, and the chat can't tell
    which tool ran, so `show_ui` draws nothing. This setting, for our sessions only, stops it."""
    if Path(command[0]).stem != "omp":
        return command
    return [*command, f"--config={OMP_SETTINGS}"]


def add_opencode_plugin(command: str, cwd: Path) -> None:
    """Give OpenCode a `search` tool its models can call, keep this app's tools out of Code
    Mode so the chat sees which one ran, and take away its paid media tools.
    The protocol has no way to do either, and OpenCode's background server doesn't see our
    environment, so it is a plugin file in the folder the agent works in."""
    if Path(next(iter(shlex.split(command)), "")).stem not in ("opencode", "opencode2"):
        return
    source = OPENCODE_PLUGIN.read_text(encoding="utf-8").replace("__APP__", APP.slug)
    target = cwd / ".opencode" / "plugins" / "app-tool-search.js"
    try:
        if not target.is_file() or target.read_text(encoding="utf-8") != source:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(source, encoding="utf-8")
    except OSError:
        log.warning("couldn't add the OpenCode plugin in %s", cwd, exc_info=True)


@dataclass(frozen=True)
class Agent:
    """The agent a chat uses."""

    provider_id: str
    name: str
    command: str
    model: str
    mcp_url: str | None = None
    """This app's MCP endpoint, for the agent to use its tools."""
    mcp_tools: frozenset[str] = frozenset()
    """What that endpoint offers. It all only reads, so none of it needs the admin."""
    asks: Asks | None = None
    """Where permission requests wait. None denies them all: nobody is there."""
    local_mcp: tuple[LocalMcp, ...] = ()
    """MCP servers installed here; the agent is given them, and uses their tools without asking."""
    gated_tools: frozenset[str] = frozenset()
    """This app's tools that change something. Offered only when the admin is there to approve."""
    integrations: tuple[AiIntegration, ...] = ()
    """The admin's MCP servers, offered through this app's endpoint under the same rule."""
    box: SecretBox | None = None
    instructions: str = ""
    """The admin's own, told to a session when it starts."""


class Asks:
    """Permission requests and questions waiting for the admin, per conversation."""

    def __init__(self) -> None:
        self._waiting: dict[str, dict[str, tuple[history.ChatPart, asyncio.Future[Any]]]] = {}

    def waiting(self, conversation_id: str) -> list[history.ChatPart]:
        return [part for part, _ in self._waiting.get(conversation_id, {}).values()]

    def answer(self, conversation_id: str, call_id: str, given: Any) -> str | None:
        """The tool's name, or None if nothing was waiting under that id."""
        found = self._waiting.get(conversation_id, {}).get(call_id)
        if found is None or found[1].done():
            return None
        found[1].set_result(given)
        return found[0].name

    async def wait(
        self, conversation_id: str, part: history.ChatPart, announce: Callable[[], None]
    ) -> Any:
        """What the admin answered, or None if nobody did in time."""
        future: asyncio.Future[Any] = asyncio.get_running_loop().create_future()
        here = self._waiting.setdefault(conversation_id, {})
        here[part.id] = (part, future)
        announce()
        try:
            return await asyncio.wait_for(future, ANSWER_TIMEOUT)
        except TimeoutError:
            return None
        finally:
            here.pop(part.id, None)
            if not here:
                self._waiting.pop(conversation_id, None)


# ----------------------------------------------------------------------------- process


@contextlib.asynccontextmanager
async def _connect(
    command: str, cwd: Path, client: Any, asks: bool = False
) -> AsyncIterator[tuple[Any, schema.InitializeResponse]]:
    """Start the agent and shake hands. It and its children are killed on the way out."""
    try:
        process = await asyncio.create_subprocess_exec(
            *own_settings(argv(command)),
            cwd=cwd,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            # Its own sign-in, from the home folder; not the server's keys.
            env=processes.environment("USER", "LOGNAME", "TMPDIR", "XDG_CONFIG_HOME") | _TOOL_WAIT,
            limit=LINE_LIMIT,
            start_new_session=True,
        )
    except OSError as exc:
        raise ProviderError(f"Couldn't start the agent: {exc}") from exc
    errors = bytearray()

    async def drain() -> None:
        assert process.stderr is not None
        while chunk := await process.stderr.read(4096):
            errors.extend(chunk)
            del errors[:-4000]

    drained = asyncio.create_task(drain())
    # Questions are still an unstable part of the protocol.
    connection = acp.connect_to_agent(
        client, process.stdin, process.stdout, use_unstable_protocol=True
    )
    # Only said when someone is there to answer.
    can_ask = schema.ClientCapabilities(
        elicitation=schema.ElicitationCapabilities(form=schema.ElicitationFormCapabilities())
    )
    try:
        async with asyncio.timeout(START_TIMEOUT):
            hello = await connection.initialize(
                protocol_version=acp.PROTOCOL_VERSION,
                client_capabilities=can_ask if asks else None,
                client_info=schema.Implementation(name=APP.slug, version=__version__),
            )
        yield connection, hello
    except (acp.RequestError, ConnectionError, TimeoutError, EOFError) as exc:
        log.warning("agent %r failed: %s", command, errors.decode(errors="replace"))
        why = str(exc) or "it didn't answer in time"
        raise ProviderError(
            f"The agent failed: {why}. Check that it works and is signed in on the server."
        ) from exc
    finally:
        with contextlib.suppress(Exception):
            await connection.close()
        if hasattr(os, "killpg"):
            with contextlib.suppress(ProcessLookupError, PermissionError):
                os.killpg(process.pid, signal.SIGKILL)
        elif process.returncode is None:
            process.kill()
        await process.wait()
        drained.cancel()


def _model_option(options: Sequence[Any] | None) -> Any | None:
    return next((o for o in options or () if o.category == "model" and hasattr(o, "options")), None)


def _values(option: Any) -> list[str]:
    """The choices of a select option, which may be grouped."""
    found: list[str] = []
    for entry in option.options:
        found += [o.value for o in getattr(entry, "options", None) or [entry]]
    return found


class _Silent:
    """A client for asking an agent about itself."""

    def on_connect(self, conn: Any) -> None:
        pass

    async def session_update(self, session_id: str, update: Any, **_: Any) -> None:
        pass

    async def request_permission(self, **_: Any) -> schema.RequestPermissionResponse:
        return schema.RequestPermissionResponse(outcome=schema.DeniedOutcome(outcome="cancelled"))


class _Listener(_Silent):
    """Keeps what the agent answers. Anything it asks permission for is denied."""

    def __init__(self) -> None:
        self.said: list[str] = []

    async def session_update(self, session_id: str, update: Any, **_: Any) -> None:
        if update.session_update == "agent_message_chunk" and update.content.type == "text":
            self.said.append(update.content.text)


ASK_TIMEOUT = 300


async def ask_once(command: str, model: str, prompt: str) -> str:
    """One answer from an agent: in an empty folder, with none of this app's tools, and every
    permission denied. An agent set up to act without asking still can. Raises ProviderError."""
    listener = _Listener()
    with tempfile.TemporaryDirectory() as folder:
        async with (
            _connect(command, Path(folder), listener) as (connection, _),
            asyncio.timeout(ASK_TIMEOUT),
        ):
            session = await connection.new_session(cwd=folder, mcp_servers=[])
            option = _model_option(session.config_options)
            if model != DEFAULT_MODEL and option and model in _values(option):
                await connection.set_config_option(
                    session_id=session.session_id, config_id=option.id, value=model
                )
            await connection.prompt(
                session_id=session.session_id,
                prompt=[schema.TextContentBlock(type="text", text=prompt)],
            )
    return "".join(listener.said)


_listed: dict[str, tuple[float, list[str]]] = {}


async def list_models(command: str, data_dir: Path, fresh: bool = False) -> list[str]:
    """The agent's own models, its configured one first. Raises ProviderError."""
    if not fresh and (found := _listed.get(command)) and time.monotonic() - found[0] < LISTED_FOR:
        return found[1]
    cwd = workspace.agent_root(data_dir)
    async with _connect(command, cwd, _Silent()) as (connection, _), asyncio.timeout(START_TIMEOUT):
        session = await connection.new_session(cwd=str(cwd), mcp_servers=[])
        option = _model_option(session.config_options)
    models = [DEFAULT_MODEL, *(_values(option) if option else [])]
    _listed[command] = (time.monotonic(), models)
    return models


# ----------------------------------------------------------------------------- one reply


def _clip(text: str) -> str:
    return text if len(text) <= STORED_CHARS else text[:STORED_CHARS] + "…"


def _safe(name: str) -> str:
    """Providers accept only these in a tool's name or call id."""
    return re.sub(r"[^a-zA-Z0-9_-]", "_", name)[:64] or "tool"


def _name(call: Any) -> str:
    raw = getattr(call, "raw_input", None)
    if isinstance(raw, dict) and isinstance(raw.get("tool"), str):  # asked for another call
        return _safe(raw["tool"])
    title = (getattr(call, "title", None) or "").split(":")[0]
    if not re.fullmatch(r"[\w .-]{1,40}", title):
        title = ""
    return _safe(getattr(call, "name", None) or title or getattr(call, "kind", None) or "tool")


def _arguments(call: Any) -> dict[str, Any]:
    raw = getattr(call, "raw_input", None)
    if not isinstance(raw, dict):
        raw = {"input": raw} if raw is not None else {"title": call.title or ""}
    cleaned = harness._redact(raw)
    if len(json.dumps(cleaned, default=str)) > STORED_CHARS:
        return {"input": _clip(json.dumps(cleaned, default=str))}
    return cleaned


def _result(update: Any) -> str:
    texts = []
    for item in update.content or ():
        if item.type == "content" and item.content.type == "text":
            texts.append(item.content.text)
        elif item.type == "diff":
            texts.append(f"{item.path}:\n{item.new_text}")
    if not texts and update.raw_output is not None:
        texts.append(json.dumps(update.raw_output, default=str))
    return _clip(harness._redact("\n".join(texts)))


def _pictures(update: Any) -> list[str]:
    return [
        history.data_url(item.content.mime_type, item.content.data)
        for item in update.content or ()
        if item.type == "content"
        and item.content.type == "image"
        and item.content.mime_type in history.PICTURE_TYPES
        and len(item.content.data) <= PICTURE_CHARS
    ][: history.MOST_PICTURES]


def _decided(options: list[Any], approved: bool) -> schema.RequestPermissionResponse:
    # Once only: "always" would stop the admin being asked.
    wanted = "allow_once" if approved else "reject_once"
    option = next((o for o in options if o.kind == wanted), None)
    if option is None:
        return schema.RequestPermissionResponse(outcome=schema.DeniedOutcome(outcome="cancelled"))
    return schema.RequestPermissionResponse(
        outcome=schema.AllowedOutcome(outcome="selected", option_id=option.option_id)
    )


@dataclass
class _Call:
    name: str
    args: dict[str, Any]
    result: str | None = None
    outcome: str = "success"
    pictures: list[str] = field(default_factory=list)
    reads_app: bool = False
    """One of this app's own read-only tools."""


@dataclass
class Reply:
    """One reply, gathered as it arrives, so a stopped one can still be saved."""

    agent: Agent
    context: ToolContext
    conversation_id: str
    before: list[ModelMessage]
    prompt: str
    emit: Emit
    session_id: str | None = None
    attachments: list[str | BinaryContent] = field(default_factory=list)
    plan: list[dict[str, str]] | None = None
    """The agent's own steps, if it says."""
    window: dict[str, int] | None = None
    """Tokens in the agent's context and how many fit, if it says."""
    cost: float = 0
    """What this reply added, in US dollars, if the agent says."""
    session_cost: float = 0
    _items: list[TextPart | ThinkingPart | str] = field(default_factory=list)
    """Text and thinking, and the ids of tool calls, in order."""
    _calls: dict[str, _Call] = field(default_factory=dict)
    _listening: bool = False
    _app_tools: frozenset[str] = frozenset()
    """The names the agent calls the app's tools by, once it has been given them."""
    _waiting: set[asyncio.Task[bool]] = field(default_factory=set)
    """Approvals the app's endpoint is waiting for."""
    _over: bool = False

    async def run(self) -> None:
        cwd = workspace.agent_root(self.context.data_dir, self.conversation_id)
        if not cwd.is_dir():
            raise ProviderError("The folder this chat works in is gone, so the agent can't work")
        add_opencode_plugin(self.agent.command, cwd)
        bridge = await self._bridge()
        with self._tools(bridge) as servers:
            asks = self.agent.asks is not None
            async with _connect(self.agent.command, cwd, self, asks) as (connection, hello):
                can = hello.agent_capabilities
                if not (can and can.mcp_capabilities and can.mcp_capabilities.http):
                    servers = []
                names = self.agent.mcp_tools
                if bridge:
                    names |= bridge.gated | frozenset(bridge.remote)
                # The endpoint asks the admin itself, so the agent's own request is let through.
                offered = [(APP.slug, names)] if servers else []
                # Stdio servers are part of the protocol: every agent takes them.
                for server in self.agent.local_mcp:
                    servers = [
                        *servers,
                        schema.McpServerStdio(
                            name=server.name, command=server.command, args=list(server.args), env=[]
                        ),
                    ]
                    offered.append((server.name, server.tools))
                # Exact names: another server could be called like one of these.
                self._app_tools = frozenset(
                    f"mcp__{name}{separator}{tool}"
                    for server, tools in offered
                    for name in (server, server.replace("-", "_"))
                    for separator in ("_", "__")
                    for tool in tools
                )
                async with asyncio.timeout(START_TIMEOUT):
                    options, resumed = await self._open(connection, can, str(cwd), servers)
                    await self._pick_model(connection, options)
                text = self.prompt if resumed else self._with_context()
                text = "\n\n".join([text, *(a for a in self.attachments if isinstance(a, str))])
                pictures = [a for a in self.attachments if isinstance(a, BinaryContent)]
                if pictures and not (
                    can and can.prompt_capabilities and can.prompt_capabilities.image
                ):
                    self.emit("error", "This agent takes no pictures; only the text was sent")
                    pictures = []
                self._listening = True
                try:
                    async with asyncio.timeout(REPLY_TIMEOUT):
                        done = await connection.prompt(
                            session_id=self.session_id,
                            prompt=[
                                schema.TextContentBlock(type="text", text=text),
                                *(
                                    schema.ImageContentBlock(
                                        type="image",
                                        data=base64.b64encode(p.data).decode("ascii"),
                                        mime_type=p.media_type,
                                    )
                                    for p in pictures
                                ),
                            ],
                        )
                except asyncio.CancelledError:
                    with contextlib.suppress(Exception):
                        async with asyncio.timeout(2):
                            await connection.cancel(session_id=self.session_id)
                    raise
                if done.stop_reason not in ("end_turn", "cancelled"):
                    self.emit("error", f"The agent stopped early: {done.stop_reason}")

    async def _bridge(self) -> mcp_server.Bridge | None:
        """What the agent gets only because the admin is there to approve each call."""
        if self.agent.asks is None or not self.agent.mcp_url:
            return None
        remote: dict[str, integrations.RemoteTool] = {}
        if self.agent.box and self.agent.integrations:
            rows = list(self.agent.integrations)
            remote, failed = await integrations.remote_tools(rows, self.agent.box)
            for name in failed:
                self.emit("error", f"Couldn't use the integration “{name}”")
        return mcp_server.Bridge(self._approve, self.agent.gated_tools, remote)

    async def _approve(self, name: str, args: dict[str, Any]) -> bool:
        """A call to the app's endpoint that needs the admin."""
        if self._over:
            return False
        call_id = f"app-{uuid.uuid4().hex}"
        call = _Call(_safe(name), harness._redact(args))
        self._add(call_id, call)
        asking = asyncio.create_task(self._ask(call_id, call))
        self._waiting.add(asking)
        try:
            approved = await asking
        except asyncio.CancelledError:
            if not self._over:
                raise
            return False  # the reply ended first: nothing runs
        finally:
            self._waiting.discard(asking)
        call.result = "Approved." if approved else "Denied."
        self.emit("tool_result", {"id": call_id, "result": call.result})
        return approved and not self._over

    @contextlib.contextmanager
    def _tools(self, bridge: mcp_server.Bridge | None = None):
        """This app's tools for the agent, with a token that ends with the reply."""
        if not self.agent.mcp_url:
            yield []
            return
        with mcp_server.temporary_token(self.context.user_id, bridge) as token:
            try:
                yield [
                    schema.HttpMcpServer(
                        type="http",
                        name=APP.slug,
                        url=self.agent.mcp_url,
                        headers=[schema.HttpHeader(name="Authorization", value=f"Bearer {token}")],
                    )
                ]
            finally:
                self._over = True
                for asking in self._waiting:
                    asking.cancel()

    def _previous(self) -> dict[str, Any]:
        """What the last reply was, if this agent wrote it."""
        for message in reversed(self.before):
            if isinstance(message, ModelResponse):
                details = message.provider_details or {}
                return details if details.get("agent") == self.agent.provider_id else {}
        return {}

    async def _open(
        self, connection: Any, can: Any, cwd: str, servers: list[Any]
    ) -> tuple[Sequence[Any] | None, bool]:
        previous = self._previous()
        if session_id := previous.get("session"):
            again = None
            if can and can.session_capabilities and can.session_capabilities.resume is not None:
                again = connection.resume_session
            elif can and can.load_session:
                again = connection.load_session
            if again:
                try:
                    found = await again(session_id=session_id, cwd=cwd, mcp_servers=servers)
                except acp.RequestError:
                    log.info("agent session %s is gone; starting another", session_id)
                else:
                    self.session_id = session_id
                    self.session_cost = previous.get("cost", 0)
                    return found.config_options, True
        session = await connection.new_session(cwd=cwd, mcp_servers=servers)
        self.session_id = session.session_id
        return session.config_options, False

    async def _pick_model(self, connection: Any, options: Sequence[Any] | None) -> None:
        if self.agent.model == DEFAULT_MODEL:
            return
        option = _model_option(options)
        if option is None or self.agent.model not in _values(option):
            raise ProviderError(f"The agent doesn't offer the model “{self.agent.model}”")
        await connection.set_config_option(
            session_id=self.session_id, config_id=option.id, value=self.agent.model
        )

    def _with_context(self) -> str:
        """The prompt, for a session that knows nothing yet."""
        intro = (
            f"You are the assistant in {APP.name}: {APP.description}. You are talking with "
            "its admin in a chat window. Use Markdown. "
            f"The {APP.name} tools, including those of the admin's MCP servers, and its skills "
            "come first: use them before your own tools, MCP servers or skills for the same job. "
            f"When the {APP.name} tools include list_skills, read the skill that fits a task "
            "before you do it."
        )
        said = [
            f"{'Admin' if m.role == 'user' else 'Assistant'}: {p.text}"
            for m in history.ui_messages(self.before)
            for p in m.parts
            if p.type == "text"
        ]
        if self.agent.instructions:
            intro += f"\n\n{self.agent.instructions}"
        if said:
            intro += "\n\nThe conversation so far:\n" + "\n".join(said)[-REPLAY_CHARS:]
        return f"{intro}\n\nThe admin's message:\n{self.prompt}"

    # ----- what the agent calls

    def on_connect(self, conn: Any) -> None:
        pass

    async def session_update(self, session_id: str, update: Any, **_: Any) -> None:
        if not self._listening:  # loading a session replays it
            return
        kind = update.session_update
        if kind in ("agent_message_chunk", "agent_thought_chunk"):
            if update.content.type == "text" and update.content.text:
                thinking = kind == "agent_thought_chunk"
                self._say(ThinkingPart if thinking else TextPart, update.content.text)
                self.emit("thinking" if thinking else "text", update.content.text)
        elif kind in ("tool_call", "tool_call_update"):
            self._tool(update)
        elif kind in ("plan", "plan_update"):
            entries = getattr(getattr(update, "plan", update), "entries", None)
            if entries is not None:
                self.plan = [
                    {"id": str(i), "content": _clip(e.content), "status": e.status}
                    for i, e in enumerate(entries[:100])
                ]
                self.emit("plan", self.plan)
        elif kind == "usage_update":
            self.window = {"used": update.used, "limit": update.size}
            if not (update.cost and update.cost.currency == "USD"):
                return
            self.cost += max(0, update.cost.amount - self.session_cost)
            self.session_cost = update.cost.amount

    def _say(self, part: type[TextPart] | type[ThinkingPart], text: str) -> None:
        if self._items and type(self._items[-1]) is part:
            text = self._items.pop().content + text
        self._items.append(part(text))

    def _add(self, call_id: str, call: _Call) -> None:
        self._calls[call_id] = call
        self._items.append(call_id)
        self._announce(call_id, call)

    def _announce(self, call_id: str, call: _Call) -> None:
        args = json.dumps(call.args, default=str)
        self.emit("tool", {"id": call_id, "name": call.name, "args": args})

    def _tool(self, update: Any) -> None:
        call_id = _safe(update.tool_call_id)
        call = self._calls.get(call_id)
        if call is None:
            if update.session_update != "tool_call":
                return
            # By the tool's name only, never its title: a title can be any text.
            reads_app = getattr(update, "name", None) in self._app_tools
            call = _Call(_name(update), _arguments(update), reads_app=reads_app)
            self._add(call_id, call)
        elif call.name == QUESTION_TOOL:
            return  # the card took this call's place, and keeps the answer
        elif getattr(update, "raw_input", None) and (args := _arguments(update)) != call.args:
            # Some agents announce a call empty and send what it was given afterwards.
            call.args = args
            self._announce(call_id, call)
        if update.status not in ("completed", "failed") and update.content:
            call.pictures = _pictures(update) or call.pictures
            self.emit("tool_output", {"id": call_id, "result": history.text_of(_result(update))})
        if update.status in ("completed", "failed"):
            if call.outcome != "denied":
                call.outcome = "failed" if update.status == "failed" else "success"
            call.result = _result(update) or call.result or ""
            done = {"id": call_id, "result": history.text_of(call.result)}
            call.pictures = _pictures(update) or call.pictures
            if call.pictures:
                done["pictures"] = call.pictures
            if call.outcome == "failed":
                done["status"] = "error"
            self.emit("tool_result", done)

    async def request_permission(
        self, session_id: str, tool_call: Any, options: list[Any], **_: Any
    ) -> schema.RequestPermissionResponse:
        call_id = _safe(tool_call.tool_call_id)
        call = self._calls.get(call_id)
        # Some agents ask under an id of its own, not the tool call's.
        own = call is None
        if call is None:
            call = _Call(_name(tool_call), _arguments(tool_call))
            self._add(call_id, call)
        if call.reads_app:
            return _decided(options, True)
        approved = await self._ask(call_id, call)
        if own:
            call.result = "Approved." if approved else "Denied."
            self.emit("tool_result", {"id": call_id, "result": call.result})
        return _decided(options, approved)

    # ----- what to keep

    async def _ask(self, call_id: str, call: _Call) -> bool:
        """Show the Approve card for a call and wait. No one there means no."""
        approved = False
        if self.agent.asks is not None:
            part = history.ChatPart(
                type="tool",
                id=call_id,
                name=call.name,
                args=json.dumps(call.args, default=str),
                status="pending",
            )
            given = await self.agent.asks.wait(
                self.conversation_id,
                part,
                lambda: self.emit("permission", part.model_dump()),
            )
            approved = bool(given and given.approved)
        self.emit("permission_done", {"id": call_id})
        if not approved:
            call.outcome = "denied"
        with contextlib.suppress(Exception), Session(self.context.engine) as db:
            action = "assistant.approve" if approved else "assistant.deny"
            audit.record(db, self.context.username, action, f"{self.agent.name}: {call.name}"[:255])
        return approved

    async def create_elicitation(self, message: str, mode: Any, **_: Any) -> Any:
        """The agent asks the admin something; the reply waits for the answer."""
        form = getattr(mode, "root", mode)
        asked = questions.fields(message, getattr(form, "requested_schema", None))
        if not asked or self.agent.asks is None:
            return schema.DeclineElicitationResponse(action="decline")
        shown = [f.question.model_dump() for f in asked]
        # An agent's own question tool asks through here: the card replaces that call, so the
        # question shows once. Another tool that stops to ask keeps its own entry.
        call_id = _safe(getattr(form, "tool_call_id", None) or "")
        asker = self._calls.get(call_id)
        if asker is None or asker.name == QUESTION_TOOL or "questions" not in asker.args:
            call_id = f"question-{uuid.uuid4().hex}"
        call = _Call(QUESTION_TOOL, {"questions": shown})
        # Not `_add`: the card needs the questions, which the "tool" event doesn't carry.
        if call_id not in self._calls:
            self._items.append(call_id)
        self._calls[call_id] = call
        part = history.ChatPart(
            type="tool",
            id=call_id,
            name=call.name,
            args=json.dumps(call.args),
            status="pending",
            questions=[f.question for f in asked],
        )
        given = await self.agent.asks.wait(
            self.conversation_id, part, lambda: self.emit("permission", part.model_dump())
        )
        self.emit("permission_done", {"id": call_id})
        answers = given.answers if given else None
        call.outcome = "success"
        if answers is None:
            call.result = "Skipped." if given else "Nobody answered."
        else:
            call.result = questions.told(asked, answers)
        self.emit("tool_result", {"id": call_id, "result": call.result})
        if answers is None:
            return (
                schema.DeclineElicitationResponse(action="decline")
                if given
                else schema.CancelElicitationResponse(action="cancel")
            )
        return schema.AcceptElicitationResponse(
            action="accept", content=questions.content(asked, answers)
        )

    def messages(self) -> list[ModelMessage]:
        """This reply in the chat's format: each tool call followed by its result."""
        out: list[ModelMessage] = []
        unanswered = history.unanswered(self.before)
        if unanswered:
            text = "Not approved: the admin sent a new message instead."
            out.append(
                ModelRequest(
                    parts=[
                        ToolReturnPart(c.tool_name, text, c.tool_call_id, outcome="denied")
                        for c in unanswered
                    ]
                )
            )
        content = [self.prompt, *self.attachments] if self.attachments else self.prompt
        out.append(ModelRequest(parts=[UserPromptPart(content)]))
        details: dict[str, Any] = {"agent": self.agent.provider_id}
        if self.session_id:
            details |= {"session": self.session_id, "cost": self.session_cost}
        if self.window:
            details["context"] = self.window
        if self.plan is not None:
            details["plan"] = self.plan
        parts: list[Any] = []

        def respond() -> None:
            out.append(ModelResponse(parts=list(parts), provider_details=details))
            parts.clear()

        for item in self._items:
            if not isinstance(item, str):
                parts.append(item)
                continue
            call = self._calls[item]
            parts.append(ToolCallPart(call.name, call.args, tool_call_id=item))
            respond()
            outcome = call.outcome if call.result is not None else "failed"
            result = call.result if call.result is not None else "Interrupted before it finished."
            returned = ToolReturnPart(call.name, result, item, outcome=outcome)
            if call.pictures:
                returned.metadata = {"pictures": call.pictures}
            out.append(ModelRequest(parts=[returned]))
        if parts:
            respond()
        return out
