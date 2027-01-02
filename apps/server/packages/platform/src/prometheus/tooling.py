"""What an assistant tool gets to work with.

A feature's tools are pydantic-ai tools taking `RunContext[ToolContext]`. Give a tool
`requires_approval=True` when it changes anything: the chat then shows the call with
Approve and Deny, and runs it only once approved.
"""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path

from fastapi import FastAPI
from pydantic_ai import Tool
from sqlalchemy import Engine

from prometheus.jobs import Job


def changes(tool: Tool) -> bool:
    """Whether a tool changes anything. `metadata={"changes": True}` says so for one that runs
    with no Approve card, which is then kept from whatever may only look."""
    return tool.requires_approval or bool((tool.metadata or {}).get("changes"))


@dataclass(frozen=True)
class ToolContext:
    engine: Engine
    user_id: int
    username: str
    """The admin who is chatting; record changes in the audit log under this name."""
    data_dir: Path


@dataclass(frozen=True)
class Action:
    id: str
    """The web UI names it from `automation.actions.<id>` in the settings translations."""
    run: Callable[[FastAPI, ToolContext, str, Job], Awaitable[None]]
    """`(app, who, prompt, job)`. Raise to fail the run."""
    needs_prompt: bool = False


@dataclass(frozen=True)
class Specialist:
    """A helper with a job of its own, that the assistant can delegate to."""

    name: str
    description: str
    instructions: str
    tools: frozenset[str]
    """The names of the app's tools it may use."""


@dataclass(frozen=True)
class LocalMcp:
    """An MCP server this app installed on its own machine, for every agent it runs. Its tools are
    called without asking the admin, so a feature offers one only where the admin chose that."""

    name: str
    command: str
    tools: tuple[str, ...]
    """By name, so that an agent's requests to use them can be told from others."""
    note: str = ""
    """What the assistant is told about them."""
    args: tuple[str, ...] = ()
    """What the command is started with."""


def preapproved(tool: Tool, context: ToolContext) -> bool:
    """Whether a person has already said yes to this tool, so it needn't ask. A tool that can be
    allowed ahead carries `metadata={"preapproved": fn}`, with `fn(context) -> bool`."""
    allowed = (tool.metadata or {}).get("preapproved")
    return bool(allowed and allowed(context))
