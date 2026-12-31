"""Lets the assistant run commands in a throwaway container. Off unless app.json names it.

Even then an admin has to turn it on, and approve every command. The container has no
network and sees one folder of the server: the assistant's workspace.
"""

import asyncio
import os
import secrets
import shutil

from pydantic_ai import RunContext, Tool, ToolDefinition
from sqlmodel import Session

from prometheus import audit, processes, workspace
from prometheus.api.ai_settings import load_ai_settings
from prometheus.features import Feature
from prometheus.identity import APP
from prometheus.tooling import ToolContext

IMAGE = "python:3.13-slim"
TIMEOUT = 300
"""Long enough to pull the image on first use."""


def _engine() -> str | None:
    return shutil.which("docker") or shutil.which("podman")


def _enabled(context: ToolContext) -> bool:
    with Session(context.engine) as db:
        return load_ai_settings(db).sandbox_enabled


async def run_in_sandbox(ctx: RunContext[ToolContext], command: str) -> str:
    """Run a shell command in an isolated Linux container with Python and no network.

    Your workspace is its working folder. Nothing else is kept between commands.

    Args:
        command: A POSIX sh command line.
    """
    if not _enabled(ctx.deps):
        return "Not run: the admin has turned the sandbox off."
    engine = _engine()
    if engine is None:
        return "Not run: neither Docker nor Podman is installed on the server."
    with Session(ctx.deps.engine) as db:
        audit.record(db, ctx.deps.username, "assistant.sandbox", command[:255])
    name = f"{APP.slug}-sandbox-{secrets.token_hex(6)}"
    argv = [engine, "run", "--rm", "--name", name, "--network", "none",
            "--memory", "512m", "--cpus", "1", "--pids-limit", "256",
            "--cap-drop", "ALL", "--security-opt", "no-new-privileges"]  # fmt: skip
    if hasattr(os, "getuid"):  # So the files it makes belong to us, not to root.
        argv += ["--user", f"{os.getuid()}:{os.getgid()}"]
    argv += ["--volume", f"{workspace.root(ctx.deps.data_dir)}:/work", "--workdir", "/work"]
    argv += [IMAGE, "sh", "-c", command]
    env = processes.environment("DOCKER_HOST", "DOCKER_CONTEXT", "XDG_RUNTIME_DIR")
    finished = False
    try:
        result = await processes.run(argv, TIMEOUT, env)
        finished = result.startswith("Exit code")
        return result
    finally:
        # Stopping the client leaves the container running: remove it by name.
        if not finished:
            await asyncio.shield(processes.run([engine, "rm", "--force", name], 30, env))


async def _when_enabled(
    ctx: RunContext[ToolContext], tool: ToolDefinition
) -> ToolDefinition | None:
    return tool if _enabled(ctx.deps) and _engine() else None


feature = Feature(
    tools=(
        Tool(
            run_in_sandbox,
            requires_approval=True,
            prepare=_when_enabled,
            metadata={"reviewable": False, "remote": False},
        ),
    )
)
