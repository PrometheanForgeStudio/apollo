"""What the app gives this package. It calls `configure` before anything here is used."""

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from muse_studio.work import Checks, Work


@dataclass(frozen=True)
class Host:
    name: str
    """The app's name, for messages."""
    noun: str
    """What a project is, such as "game"."""
    home: str
    """The folder inside a project that holds what the app keeps about it."""
    project_schema: str
    tasks_schema: str
    env_prefix: str
    source_assets: str
    """Where files go when the engine's configuration doesn't say."""
    ignore_files: tuple[str, ...]
    """Empty files put in `home`, such as one that keeps a game engine out of it."""
    roles: Path
    """The folder of the app's own roles, one Markdown file each."""
    everyone_tools: tuple[str, ...]
    """Tools every role has."""
    tool_groups: Mapping[str, tuple[str, ...]]
    """The tools a role file can name, by group."""
    categories: tuple[str, ...]
    """The kinds of asset there are. The first one is what a new asset is unless told."""
    targets: tuple[str, ...]
    """What an asset can be made for. The first one is what a new asset is unless told."""
    repo_folders: tuple[str, ...]
    """Folders of the repository the browser may read, besides the source assets."""
    work: Work
    checks: Checks


_host: Host | None = None


def configure(value: Host) -> None:
    global _host
    _host = value


def host() -> Host:
    if _host is None:
        raise RuntimeError("muse_studio.host.configure was not called")
    return _host
