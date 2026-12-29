"""What every agent tool needs: the open project, writing down what was done, and what a tool
may be offered as."""

from pydantic_ai import RunContext
from sqlmodel import Session

from prometheus import audit
from prometheus.studio.projects import Project, ProjectStore
from prometheus.tooling import ToolContext

PROPOSES = {"proposes": True}
"""Only queues work, or writes inside the library, so agents over MCP may have it too."""


def active_project(ctx: RunContext[ToolContext]) -> Project:
    return ProjectStore(ctx.deps.data_dir).active()


def audit_call(ctx: RunContext[ToolContext], action: str, target: str) -> None:
    with Session(ctx.deps.engine) as db:
        audit.record(db, ctx.deps.username, f"{action}.assistant", target)
