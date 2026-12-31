"""The one folder the coding and sandbox features work in, inside the data folder."""

from collections.abc import Callable
from pathlib import Path


def root(data_dir: Path) -> Path:
    folder = data_dir / "assistant" / "workspace"
    folder.mkdir(parents=True, exist_ok=True)
    return folder.resolve()


_agent_roots: dict[Path, Callable[[], Path | None]] = {}


def set_agent_root(data_dir: Path, where: Callable[[], Path | None] | None) -> None:
    """Let a feature say which folder external agents work in (the workspace otherwise)."""
    if where is None:
        _agent_roots.pop(data_dir, None)
    else:
        _agent_roots[data_dir] = where


_chat_roots: dict[Path, Callable[[str], Path | None]] = {}


def set_chat_root(data_dir: Path, where: Callable[[str], Path | None] | None) -> None:
    """A feature may give one chat's external agent a folder of its own."""
    if where is None:
        _chat_roots.pop(data_dir, None)
    else:
        _chat_roots[data_dir] = where


def agent_root(data_dir: Path, conversation_id: str | None = None) -> Path:
    own = _chat_roots.get(data_dir)
    if own and conversation_id and (found := own(conversation_id)):
        return found
    where = _agent_roots.get(data_dir)
    return (where() if where else None) or root(data_dir)


def path(data_dir: Path, relative: str) -> Path | None:
    """A path inside the workspace, or None if it leads out (also through a link)."""
    base = root(data_dir)
    found = (base / relative).resolve()
    return found if found.is_relative_to(base) else None
