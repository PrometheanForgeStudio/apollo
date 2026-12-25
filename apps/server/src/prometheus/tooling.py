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
