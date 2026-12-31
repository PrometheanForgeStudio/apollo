"""Lets other AI tools use this app's features over MCP, at /api/mcp."""

import contextlib
from collections.abc import AsyncIterator

from fastapi import FastAPI

from prometheus.api import mcp_tokens
from prometheus.features import Feature
from prometheus.mcp_server import McpEndpoint

endpoint = McpEndpoint()


@contextlib.asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # A manager runs once, so each app start makes its own.
    async with endpoint.build().run():
        yield


feature = Feature(
    routers=(mcp_tokens.router,), endpoints=(("/api/mcp", endpoint),), lifespan=lifespan
)
