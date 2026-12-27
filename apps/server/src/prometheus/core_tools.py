"""Assistant tools every app has: looking up accounts and the audit log."""

import re
from collections.abc import Sequence

from pydantic_ai import RunContext, Tool
from sqlmodel import Session, col, select

from prometheus.db.models import AuditEntry, User
from prometheus.tooling import ToolContext


def list_users(ctx: RunContext[ToolContext]) -> list[dict]:
    """The accounts on this app and whether each is an admin."""
    with Session(ctx.deps.engine) as db:
        rows = db.exec(select(User).order_by(User.username)).all()
        return [{"username": u.username, "is_admin": u.is_admin} for u in rows]


def list_audit_entries(ctx: RunContext[ToolContext], limit: int = 50) -> list[dict]:
    """The newest audit log entries: who did what, and when (UTC).

    Args:
        limit: How many entries to return, at most 200.
    """
    query = select(AuditEntry).order_by(col(AuditEntry.id).desc()).limit(min(max(limit, 1), 200))
    with Session(ctx.deps.engine) as db:
        return [
            {"at": str(e.at), "username": e.username, "action": e.action, "target": e.target}
            for e in db.exec(query).all()
        ]


TOOLS = (Tool(list_users), Tool(list_audit_entries))

SEARCH_LIMIT = 10


def search_tool(tools: Sequence[Tool[ToolContext]]) -> Tool[ToolContext]:
    """A `search` tool over the app's tools. Some models call one by that name unprompted, and
    an agent with many tools needs a way to find the one that fits."""

    def search(ctx: RunContext[ToolContext], query: str = "") -> list[dict] | list[str]:
        """Find this app's tools. With a query, returns the best matches with their
        description and arguments; without one, every tool's name.

        Args:
            query: Words from a tool's name or description.
        """
        over_mcp = ctx.tool_manager is None
        found = [
            t
            for t in tools
            # Over MCP there is no one to ask, so list only what can be called there.
            if not over_mcp
            or (
                (t.metadata or {}).get("remote", True)
                and (not t.requires_approval or (t.metadata or {}).get("proposes"))
            )
        ]
        words = re.findall(r"[a-z0-9]+", query.lower())
        if not words:
            return [t.name for t in found]

        def score(tool: Tool[ToolContext]) -> int:
            name, text = tool.name.lower(), (tool.description or "").lower()
            return sum(3 if w in name else 1 if w in text else 0 for w in words)

        ranked = sorted((t for t in found if score(t)), key=score, reverse=True)
        return [
            {
                "name": t.name,
                "description": t.description,
                "arguments": t.function_schema.json_schema,
            }
            for t in ranked[:SEARCH_LIMIT]
        ]

    return Tool(search)
