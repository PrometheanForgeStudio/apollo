"""What the app gives this package. It calls `configure` before anything here is used."""

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol


class WorkspaceError(ValueError):
    pass


class Workspace(Protocol):
    """Where a run happens: an app's project."""

    name: str
    folder: Path | None
    repo_root: Path | None

    @property
    def library(self) -> Path: ...

    @property
    def source_assets(self) -> Path: ...

    def env(self) -> dict[str, str]:
        """The environment for the engine working on this workspace."""


class Workspaces(Protocol):
    def get(self, name: str) -> Workspace: ...

    def active(self) -> Workspace: ...


class EngineSettings(Protocol):
    pipeline_dir: Path

    @property
    def python(self) -> str: ...


@dataclass(frozen=True)
class Host:
    settings: Callable[[], EngineSettings]
    """Where the engine is and which Python starts it."""
    workspaces: Callable[[Path], Workspaces]
    """The workspaces kept in a data directory."""
    run_env: Callable[[Path], dict[str, str]]
    """What every run also gets, such as keys kept in the data directory."""
    home: str
    """The folder inside a workspace's folder that holds what the app keeps about it."""
    workflow_schema: str
    asset_schema_prefix: str
    run_ended: Callable[[Path, dict], None] = lambda data_dir, run: None
    """Told, once, of each run of a data directory that has ended. It returns at once."""


_host: Host | None = None


def configure(value: Host) -> None:
    global _host
    _host = value


def host() -> Host:
    if _host is None:
        raise RuntimeError("hephaestus_server.host.configure was not called")
    return _host
