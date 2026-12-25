"""The app as an MCP server: other AI tools use its features' assistant tools.

Every request needs an access token an admin made (Authorization: Bearer …). A token
normally gets only the tools that change nothing: a tool with `requires_approval=True`
needs an admin to approve it in the chat, which this protocol has no way to ask for.
A token with full control also gets the whole REST API (see prometheus.mcp_api), so it
can do what its owner can in the web app, with nobody asked. Tools marked
`metadata={"remote": False}` are never offered to either.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import logging
import secrets
from collections.abc import Iterator, Sequence

import mcp_types as types
from fastapi import FastAPI
from mcp.server.lowlevel import Server
from mcp.server.streamable_http_manager import StreamableHTTPSessionManager
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import ValidationError
from pydantic_ai import RunContext, RunUsage, Tool
from pydantic_ai.models.test import TestModel
from sqlmodel import Session, select
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.types import Receive, Scope, Send

from prometheus import __version__, audit, mcp_api
from prometheus.db.models import ApiToken, User, utcnow
from prometheus.identity import APP
from prometheus.tooling import ToolContext

log = logging.getLogger(__name__)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


_temporary: dict[str, int] = {}
"""Hashes of tokens that live as long as one reply, to the admin's id. Never stored."""


@contextlib.contextmanager
def temporary_token(user_id: int) -> Iterator[str]:
    token = secrets.token_urlsafe(32)
    _temporary[hash_token(token)] = user_id
    try:
        yield token
    finally:
        del _temporary[hash_token(token)]


def _authenticate(app: FastAPI, header: str) -> tuple[ToolContext, bool] | None:
    """Who the token belongs to, and whether it has full control."""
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
        return context, full


def offered_tools(tools: Sequence[Tool]) -> dict[str, Tool]:
    """The tools this server gives out: only ones that change nothing."""
    return {
        t.name: t
        for t in tools
        if (t.metadata or {}).get("remote", True) and not t.requires_approval
    }


class McpEndpoint:
    """ASGI app for /api/mcp. `run()` must be active while it serves."""

    def __init__(self) -> None:
        self.manager: StreamableHTTPSessionManager | None = None

    def build(self) -> StreamableHTTPSessionManager:
        async def list_tools(ctx, params) -> types.ListToolsResult:
            request: Request = ctx.request
            offered = offered_tools(request.app.state.tools)
            api = mcp_api.operations(request.app) if request.state.full_control else {}
            return types.ListToolsResult(
                tools=[
                    *(mcp_api.as_tool(o) for o in api.values()),
                    *(
                        types.Tool(
                            name=t.name,
                            description=t.tool_def.description,
                            input_schema=t.tool_def.parameters_json_schema,
                            annotations=types.ToolAnnotations(read_only_hint=True),
                        )
                        for t in offered.values()
                        if t.name not in api
                    ),
                ]
            )

        async def call_tool(ctx, params) -> types.CallToolResult:
            def answer(text: str, error: bool = False) -> types.CallToolResult:
                content = [types.TextContent(type="text", text=text)]
                return types.CallToolResult(content=content, is_error=error)

            request: Request = ctx.request
            context: ToolContext = request.state.context
            if request.state.full_control:
                operation = mcp_api.operations(request.app).get(params.name)
                if operation:
                    if not operation.reads:
                        with Session(context.engine) as db:
                            audit.record(db, context.username, "mcp.call", operation.name)
                    base = str(request.base_url).rstrip("/")
                    return await mcp_api.call(
                        request.app, operation, params.arguments or {}, context.user_id, base
                    )
            tool = offered_tools(request.app.state.tools).get(params.name)
            if tool is None:
                return answer("No such tool, or this token may not use it.", error=True)
            try:
                args = tool.function_schema.validator.validate_python(params.arguments or {})
            except ValidationError as exc:
                return answer(str(exc), error=True)
            run = RunContext(deps=context, model=TestModel(), usage=RunUsage())
            try:
                result = await tool.function_schema.call(args, run)
            except Exception:
                log.exception("MCP call of %s failed", tool.name)
                return answer("The tool failed; see the server's log.", error=True)
            return answer(result if isinstance(result, str) else json.dumps(result, default=str))

        server = Server(
            APP.slug, version=__version__, on_list_tools=list_tools, on_call_tool=call_tool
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
        request.state.context, request.state.full_control = found
        assert self.manager is not None, "the app's lifespan isn't running"
        await self.manager.handle_request(scope, receive, send)
