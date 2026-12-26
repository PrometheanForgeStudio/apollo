"""MCP servers an admin has added. Every call to their tools needs approval."""

from __future__ import annotations

import json
import logging

from fastmcp.client.transports import StdioTransport, StreamableHttpTransport
from pydantic_ai.mcp import MCPToolset
from pydantic_ai.toolsets import AbstractToolset

from prometheus.ai_secrets import unseal
from prometheus.crypto import SecretBox
from prometheus.db.models import AiIntegration
from prometheus.tooling import LocalMcp

log = logging.getLogger(__name__)


def _toolset(row: AiIntegration, box: SecretBox) -> MCPToolset:
    transport = json.loads(row.transport or "{}")
    token = unseal(box, row.secrets).get("token")
    if transport.get("type") == "http":
        headers = {}
        if token:
            header = row.token_header or "Authorization"
            headers[header] = f"Bearer {token}" if header == "Authorization" else token
        client = StreamableHttpTransport(transport["url"], headers=headers)
    else:
        # The server gets a minimal environment, not this process's.
        env = {row.token_env: token} if token and row.token_env else None
        client = StdioTransport(
            transport["command"], transport.get("args") or [], env=env, keep_alive=False
        )
    return MCPToolset(client, id=row.id)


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
            ready.append(toolset.approval_required().prefixed(row.id))
    return ready, failed


async def local_toolsets(servers: list[LocalMcp]) -> tuple[list[AbstractToolset], list[str]]:
    """The app's own servers' tools, and the names of those that can't be used. No approval."""
    ready: list[AbstractToolset] = []
    failed: list[str] = []
    for server in servers:
        try:
            client = StdioTransport(server.command, [], keep_alive=False)
            toolset = MCPToolset(client, id=server.name)
            async with toolset:
                await toolset.list_tools()
        except Exception:
            log.warning("%s can't be used", server.name, exc_info=True)
            failed.append(server.name)
        else:
            ready.append(toolset.prefixed(server.name))
    return ready, failed
