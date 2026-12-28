"""The app as an MCP server: other AI tools use its features' assistant tools.

Every request needs an access token an admin made (Authorization: Bearer …). A token
normally gets only the tools that change nothing: a tool with `requires_approval=True`
needs an admin to approve it in the chat, which this protocol has no way to ask for.
Tools marked `metadata={"proposes": True}` are the exception: all they can do is queue work that
waits for a person in the web app, so the chat's own agents and full-control tokens get them too.
A token with full control also gets the whole REST API (see prometheus.mcp_api), so it
can do what its owner can in the web app, with nobody asked. Where a tool and a route have
the same name the tool wins, so that every agent sees the same arguments. Tools marked
`metadata={"remote": False}` are never offered to either.
"""

from __future__ import annotations

import base64
import contextlib
import hashlib
import json
import logging
import secrets
from collections.abc import Awaitable, Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

import mcp_types as types
from fastapi import FastAPI
from mcp.server.lowlevel import Server
from mcp.server.streamable_http_manager import StreamableHTTPSessionManager
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import ValidationError
from pydantic_ai import BinaryContent, ModelRetry, RunContext, RunUsage, Tool
from pydantic_ai.models.test import TestModel
from sqlmodel import Session, select
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.types import Receive, Scope, Send

from prometheus import __version__, audit, mcp_api
from prometheus.assistant.integrations import RemoteTool
from prometheus.db.models import ApiToken, User, utcnow
from prometheus.identity import APP
from prometheus.tooling import ToolContext, changes, preapproved

log = logging.getLogger(__name__)


INSTRUCTIONS = (
    f"{APP.name}: {APP.description}. When there is a list_skills tool, call it first and read the "
    "skill that fits the task with read_skill before you do it. Use these tools and skills before "
    "your own for the same job."
)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


_temporary: dict[str, int] = {}
"""Hashes of tokens that live as long as one reply, to the admin's id. Never stored."""


@dataclass(frozen=True)
class Bridge:
    """What a chat's own agent also gets for one reply: the tools that change something and the
    admin's integrations. Each call waits for `ask`, so the agent can't skip the approval."""

    ask: Callable[[str, dict[str, Any]], Awaitable[bool]]
    gated: frozenset[str] = frozenset()
    """This app's tools that need approval."""
    remote: Mapping[str, RemoteTool] = field(default_factory=dict)


_bridges: dict[str, Bridge] = {}
"""By the hash of the temporary token they belong to."""


@contextlib.contextmanager
def temporary_token(user_id: int, bridge: Bridge | None = None) -> Iterator[str]:
    token = secrets.token_urlsafe(32)
    _temporary[hash_token(token)] = user_id
    if bridge:
        _bridges[hash_token(token)] = bridge
    try:
        yield token
    finally:
        del _temporary[hash_token(token)]
        _bridges.pop(hash_token(token), None)


def _authenticate(app: FastAPI, header: str) -> tuple[ToolContext, bool, bool] | None:
    """Who the token belongs to, whether it has full control, and whether it may propose."""
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not token:
        return None
    with Session(app.state.db.engine) as db:
        hashed = hash_token(token)
        owner = _temporary.get(hashed)
        row = None
        if owner is None:
            row = db.exec(select(ApiToken).where(ApiToken.token_hash == hashed)).first()
            owner = row.user_id if row else None
        user = db.get(User, owner) if owner is not None else None
        # A token is only as good as its owner: demoting them turns it off.
        if user is None or not user.is_admin:
            return None
        if row:
            row.last_used_at = utcnow()
            db.add(row)
            db.commit()
        full = bool(row and row.full_control)
        context = ToolContext(
            app.state.db.engine, user.id, user.username, app.state.settings.data_dir
        )
        return context, full, full or row is None  # no row: a chat's own agent


def _content(part: object) -> types.TextContent | types.ImageContent:
    if isinstance(part, BinaryContent):
        data = base64.b64encode(part.data).decode()
        return types.ImageContent(type="image", data=data, mime_type=part.media_type)
    text = part if isinstance(part, str) else json.dumps(part, default=str)
    return types.TextContent(type="text", text=text)


def offered_tools(tools: Sequence[Tool], proposing: bool = False) -> dict[str, Tool]:
    """The tools this server gives out: ones that change nothing, and with `proposing` also
    the ones that only queue something for a person to approve."""
    return {
        t.name: t
        for t in tools
        if (t.metadata or {}).get("remote", True)
        and (not changes(t) or (proposing and (t.metadata or {}).get("proposes")))
    }


def gated_tools(tools: Sequence[Tool]) -> dict[str, Tool]:
    """The tools only a Bridge gives out."""
    return {
        t.name: t
        for t in tools
        if (t.metadata or {}).get("remote", True)
        and t.requires_approval
        and not (t.metadata or {}).get("proposes")
    }


def _bridged(request: Request) -> tuple[dict[str, Tool], Mapping[str, RemoteTool]]:
    """The gated tools and integration tools this request's token also gives."""
    bridge: Bridge | None = request.state.bridge
    if bridge is None:
        return {}, {}
    gated = gated_tools(request.app.state.tools)
    return {n: t for n, t in gated.items() if n in bridge.gated}, bridge.remote


class McpEndpoint:
    """ASGI app for /api/mcp. `run()` must be active while it serves."""

    def __init__(self) -> None:
        self.manager: StreamableHTTPSessionManager | None = None

    def build(self) -> StreamableHTTPSessionManager:
        async def list_tools(ctx, params) -> types.ListToolsResult:
            request: Request = ctx.request
            offered = offered_tools(request.app.state.tools, request.state.proposing)
            api = mcp_api.operations(request.app) if request.state.full_control else {}
            gated, remote = _bridged(request)
            offered = gated | offered
            return types.ListToolsResult(
                tools=[
                    *(mcp_api.as_tool(o) for n, o in api.items() if n not in offered),
                    *(
                        types.Tool(
                            name=t.name,
                            description=t.tool_def.description,
                            input_schema=t.tool_def.parameters_json_schema,
                            annotations=types.ToolAnnotations(
                                read_only_hint=not changes(t)
                            ),
                        )
                        for t in offered.values()
                    ),
                    *(r.tool for n, r in remote.items() if n not in offered),
                ]
            )

        async def call_tool(ctx, params) -> types.CallToolResult:
            def answer(text: str, error: bool = False) -> types.CallToolResult:
                content = [types.TextContent(type="text", text=text)]
                return types.CallToolResult(content=content, is_error=error)

            request: Request = ctx.request
            context: ToolContext = request.state.context
            tool = offered_tools(request.app.state.tools, request.state.proposing).get(params.name)
            gated, remote = _bridged(request)
            given = params.arguments or {}
            denied = "The admin didn't approve this. Don't call it again unless asked."
            if tool is None and params.name in gated:
                asked = not preapproved(gated[params.name], context)
                if asked and not await request.state.bridge.ask(params.name, given):
                    return answer(denied, error=True)
                tool = gated[params.name]
            elif tool is None and params.name in remote:
                if not await request.state.bridge.ask(params.name, given):
                    return answer(denied, error=True)
                try:
                    return await remote[params.name].call(given)
                except Exception:
                    log.exception("MCP call of %s failed", params.name)
                    return answer("The tool failed; see the server's log.", error=True)
            if tool is None and request.state.full_control:
                operation = mcp_api.operations(request.app).get(params.name)
                if operation:
                    if not operation.reads:
                        with Session(context.engine) as db:
                            audit.record(db, context.username, "mcp.call", operation.name)
                    base = str(request.base_url).rstrip("/")
                    return await mcp_api.call(
                        request.app, operation, params.arguments or {}, context.user_id, base
                    )
            if tool is None:
                return answer("No such tool, or this token may not use it.", error=True)
            try:
                args = tool.function_schema.validator.validate_python(params.arguments or {})
            except ValidationError as exc:
                return answer(str(exc), error=True)
            run = RunContext(deps=context, model=TestModel(), usage=RunUsage())
            try:
                result = await tool.function_schema.call(args, run)
            except ModelRetry as exc:
                return answer(exc.message, error=True)
            except Exception:
                log.exception("MCP call of %s failed", tool.name)
                return answer("The tool failed; see the server's log.", error=True)
            parts = result if isinstance(result, list) else [result]
            if any(isinstance(part, BinaryContent) for part in parts):
                return types.CallToolResult(content=[_content(part) for part in parts])
            return answer(result if isinstance(result, str) else json.dumps(result, default=str))

        server = Server(
            APP.slug,
            version=__version__,
            instructions=INSTRUCTIONS,
            on_list_tools=list_tools,
            on_call_tool=call_tool,
        )
        self.manager = StreamableHTTPSessionManager(
            server,
            json_response=True,
            stateless=True,
            # The token is what protects this; the app is served under any host name.
            security_settings=TransportSecuritySettings(enable_dns_rebinding_protection=False),
        )
        return self.manager

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        request = Request(scope)
        header = request.headers.get("authorization", "")
        found = await run_in_threadpool(_authenticate, scope["app"], header)
        if found is None:
            response = JSONResponse(
                {"detail": "An access token is needed"},
                status_code=401,
                headers={"WWW-Authenticate": "Bearer"},
            )
            await response(scope, receive, send)
            return
        scope.setdefault("state", {})
        request.state.context, request.state.full_control, request.state.proposing = found
        request.state.bridge = _bridges.get(hash_token(header.partition(" ")[2]))
        assert self.manager is not None, "the app's lifespan isn't running"
        await self.manager.handle_request(scope, receive, send)
