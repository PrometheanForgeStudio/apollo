"""Lets the assistant ask to run programs on the server. Off unless app.json names it.

Even then an admin has to turn it on and list the allowed programs, and approve every
run. There is no shell in between, so pipes and redirects aren't interpreted. An allowed
program can still do anything it is able to, including starting others.
"""

from pydantic_ai import RunContext, Tool, ToolDefinition
from sqlmodel import Session

from prometheus import audit, processes
from prometheus.api.ai_settings import load_ai_settings
from prometheus.features import Feature
from prometheus.tooling import ToolContext

TIMEOUT = 60


async def run_program(ctx: RunContext[ToolContext], argv: list[str]) -> str:
    """Run one program on the server and return its output.

    Args:
        argv: The program and its arguments, e.g. ["df", "-h"]. No pipes or redirects.
    """
    with Session(ctx.deps.engine) as db:
        settings = load_ai_settings(db)
        if not settings.shell_enabled or not argv or argv[0] not in settings.shell_commands:
            allowed = ", ".join(settings.shell_commands) or "none"
            return f"Not run: that program isn't allowed. Allowed: {allowed}."
        audit.record(db, ctx.deps.username, "assistant.shell", " ".join(argv)[:255])
    return await processes.run(argv, TIMEOUT, processes.environment())


async def _when_enabled(
    ctx: RunContext[ToolContext], tool: ToolDefinition
) -> ToolDefinition | None:
    with Session(ctx.deps.engine) as db:
        settings = load_ai_settings(db)
    return tool if settings.shell_enabled and settings.shell_commands else None


feature = Feature(
    tools=(
        Tool(
            run_program,
            requires_approval=True,
            prepare=_when_enabled,
            metadata={"reviewable": False, "remote": False},
        ),
    )
)
