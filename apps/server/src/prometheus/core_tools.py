"""Assistant tools every app has: looking up accounts and the audit log."""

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
