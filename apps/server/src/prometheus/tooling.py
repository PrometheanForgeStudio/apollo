"""What an assistant tool gets to work with.

A feature's tools are pydantic-ai tools taking `RunContext[ToolContext]`. Give a tool
`requires_approval=True` when it changes anything: the chat then shows the call with
Approve and Deny, and runs it only once approved.
"""

from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import Engine


@dataclass(frozen=True)
class ToolContext:
    engine: Engine
    user_id: int
    username: str
    """The admin who is chatting; record changes in the audit log under this name."""
    data_dir: Path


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
