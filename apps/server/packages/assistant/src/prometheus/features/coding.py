"""Lets the assistant read and change files in its workspace. Off unless app.json names it.

Even then an admin has to turn it on, and approve every change.
"""

from pydantic_ai import RunContext, Tool, ToolDefinition
from sqlmodel import Session

from prometheus import audit, workspace
from prometheus.api.ai_settings import load_ai_settings
from prometheus.features import Feature
from prometheus.tooling import ToolContext

READ_CHARS = 50_000
LIST_ENTRIES = 500
OFF = "Not done: the admin has turned the coding tools off."
OUTSIDE = "Not done: that path is outside the workspace."


def _enabled(context: ToolContext) -> bool:
    with Session(context.engine) as db:
        return load_ai_settings(db).coding_enabled


def _record(context: ToolContext, action: str, target: str) -> None:
    with Session(context.engine) as db:
        audit.record(db, context.username, action, target[:255])


async def list_files(ctx: RunContext[ToolContext], folder: str = ".") -> str:
    """List a folder of your workspace. Read AGENTS.md or CLAUDE.md first, if there is one.

    Args:
        folder: A path inside the workspace.
    """
    if not _enabled(ctx.deps):
        return OFF
    target = workspace.path(ctx.deps.data_dir, folder)
    if target is None:
        return OUTSIDE
    if not target.is_dir():
        return "No such folder."
    names = sorted(f"{p.name}/" if p.is_dir() else p.name for p in target.iterdir())
    return "\n".join(names[:LIST_ENTRIES]) or "Empty."


async def read_file(ctx: RunContext[ToolContext], file: str) -> str:
    """Read a text file in your workspace.

    Args:
        file: A path inside the workspace.
    """
    if not _enabled(ctx.deps):
        return OFF
    target = workspace.path(ctx.deps.data_dir, file)
    if target is None:
        return OUTSIDE
    if not target.is_file():
        return "No such file."
    with target.open(encoding="utf-8", errors="replace") as handle:
        text = handle.read(READ_CHARS + 1)
    return text if len(text) <= READ_CHARS else text[:READ_CHARS] + "\n[cut off]"


async def write_file(ctx: RunContext[ToolContext], file: str, content: str) -> str:
    """Create or replace a text file in your workspace.

    Args:
        file: A path inside the workspace.
        content: The whole new content.
    """
    if not _enabled(ctx.deps):
        return OFF
    target = workspace.path(ctx.deps.data_dir, file)
    if target is None:
        return OUTSIDE
    if target.is_dir():
        return "That is a folder."
    _record(ctx.deps, "assistant.file.write", file)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    except OSError as exc:
        return f"Couldn't write it: {exc.strerror}"
    return "Written."


async def edit_file(ctx: RunContext[ToolContext], file: str, old: str, new: str) -> str:
    """Replace one piece of text in a file of your workspace.

    Args:
        file: A path inside the workspace.
        old: The text to replace; it must occur exactly once.
        new: What to put there.
    """
    if not _enabled(ctx.deps):
        return OFF
    target = workspace.path(ctx.deps.data_dir, file)
    if target is None:
        return OUTSIDE
    if not target.is_file():
        return "No such file."
    try:
        text = target.read_bytes().decode("utf-8")
    except UnicodeDecodeError:
        return "That isn't a text file."
    found = text.count(old) if old else 0
    if found != 1:
        return f"Not changed: the text occurs {found} times, not once."
    _record(ctx.deps, "assistant.file.edit", file)
    target.write_bytes(text.replace(old, new).encode("utf-8"))
    return "Changed."


async def _when_enabled(
    ctx: RunContext[ToolContext], tool: ToolDefinition
) -> ToolDefinition | None:
    return tool if _enabled(ctx.deps) else None


# Chat only (`remote`), and no reviewer approves a change for the admin.
feature = Feature(
    tools=(
        *(
            Tool(f, prepare=_when_enabled, metadata={"remote": False})
            for f in (list_files, read_file)
        ),
        *(
            Tool(
                f,
                requires_approval=True,
                prepare=_when_enabled,
                metadata={"reviewable": False, "remote": False},
            )
            for f in (write_file, edit_file)
        ),
    )
)
