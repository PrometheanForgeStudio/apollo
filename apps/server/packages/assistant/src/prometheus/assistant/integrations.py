"""MCP servers an admin has added. Every call to their tools needs approval."""

from __future__ import annotations

import json
import logging
import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import Any

import mcp_types as types
from fastmcp import Client
from fastmcp.client.transports import StdioTransport, StreamableHttpTransport
from pydantic_ai.mcp import MCPToolset
from pydantic_ai.toolsets import AbstractToolset
from sqlmodel import Session, select

from prometheus import catalog
from prometheus.ai_secrets import unseal
from prometheus.assistant import catalog_plugins
from prometheus.crypto import SecretBox
from prometheus.db.models import AiIntegration
from prometheus.tooling import LocalMcp

log = logging.getLogger(__name__)


def installed(db: Session, data_dir: Path) -> list[AiIntegration]:
    """The admin's servers and the catalogs' ones. Every call to either needs approval."""
    rows = list(db.exec(select(AiIntegration)).all())
    taken = {row.id for row in rows}
    for item, entry, folder in catalog.entries(data_dir, "mcp"):
        transport = catalog_plugins.transport(
            entry.config, folder, data_dir / "catalog-data" / item
        )
        # The id is the prefix of the server's tool names.
        name = re.sub(r"[^a-z0-9-]+", "-", f"{item}-{entry.name}".lower())[:32]
        if transport and name not in taken:
            taken.add(name)
            rows.append(
                AiIntegration(
                    id=name,
                    kind="mcp-catalog",
                    name=f"{entry.name} ({item})"[:64],
                    transport=json.dumps(transport),
                )
            )
    return rows


def _transport(row: AiIntegration, box: SecretBox) -> StdioTransport | StreamableHttpTransport:
    transport = json.loads(row.transport or "{}")
    token = unseal(box, row.secrets).get("token")
    if transport.get("type") == "http":
        headers = {}
        if token:
            header = row.token_header or "Authorization"
            headers[header] = f"Bearer {token}" if header == "Authorization" else token
        return StreamableHttpTransport(transport["url"], headers=headers)
    # The server gets a minimal environment, not this process's.
    env = dict(transport.get("env") or {})
    if token and row.token_env:
        env[row.token_env] = token
    env = env or None
    return StdioTransport(
        transport["command"], transport.get("args") or [], env=env, keep_alive=False
    )


def _toolset(row: AiIntegration, box: SecretBox) -> MCPToolset:
    return MCPToolset(_transport(row, box), id=row.id)


@dataclass(frozen=True)
class RemoteTool:
    """An integration's tool, to hand on over this app's own MCP endpoint. The token it
    needs stays here."""

    tool: types.Tool
    call: Callable[[dict[str, Any]], Awaitable[types.CallToolResult]]


async def _call(
    row: AiIntegration, box: SecretBox, name: str, args: dict[str, Any]
) -> types.CallToolResult:
    async with Client(_transport(row, box)) as client:
        return await client.call_tool_mcp(name, args)


async def remote_tools(
    rows: list[AiIntegration], box: SecretBox
) -> tuple[dict[str, RemoteTool], list[str]]:
    """The reachable integrations' tools by prefixed name, and the names of those that aren't."""
    ready: dict[str, RemoteTool] = {}
    failed: list[str] = []
    for row in rows:
        try:
            async with Client(_transport(row, box)) as client:
                listed = await client.list_tools()
        except Exception:
            log.warning("integration %s can't be used", row.id, exc_info=True)
            failed.append(row.name)
            continue
        for tool in listed:
            name = f"{row.id}_{tool.name}"
            ready[name] = RemoteTool(
                tool.model_copy(update={"name": name}), partial(_call, row, box, tool.name)
            )
    return ready, failed


async def toolsets(
    rows: list[AiIntegration], box: SecretBox
) -> tuple[list[AbstractToolset], list[str]]:
    """The reachable integrations' tools, and the names of those that aren't."""
    ready: list[AbstractToolset] = []
    failed: list[str] = []
    for row in rows:
        try:
            toolset = _toolset(row, box)
            async with toolset:
                await toolset.list_tools()
        except Exception:
            log.warning("integration %s can't be used", row.id, exc_info=True)
            failed.append(row.name)
        else:
            ready.append(toolset.approval_required().prefixed(row.id).defer_loading())
    return ready, failed


async def local_toolsets(servers: list[LocalMcp]) -> tuple[list[AbstractToolset], list[str]]:
    """The app's own servers' tools, and the names of those that can't be used. No approval."""
    ready: list[AbstractToolset] = []
    failed: list[str] = []
    for server in servers:
        try:
            client = StdioTransport(server.command, list(server.args), keep_alive=False)
            toolset = MCPToolset(client, id=server.name)
            async with toolset:
                await toolset.list_tools()
        except Exception:
            log.warning("%s can't be used", server.name, exc_info=True)
            failed.append(server.name)
        else:
            ready.append(toolset.prefixed(server.name).defer_loading())
    return ready, failed
