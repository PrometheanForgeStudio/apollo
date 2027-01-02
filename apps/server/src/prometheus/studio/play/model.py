"""What a run is, and what stops one."""

import subprocess
import threading
from dataclasses import dataclass, field
from pathlib import Path

from muse_server.projects import Project
from prometheus.studio.names import HOME

Step = tuple[list[str], float | None]
"""A program to run, and the longest it may take."""


class PlayError(ValueError):
    pass


@dataclass
class Run:
    kind: str
    """game, build (an export being played), tests, simulate, script, export or install."""
    project: str
    build: str | None
    log: Path
    request: Path
    """Where a picture is asked for."""
    inputs: Path
    """Where input for the game is left."""
    preset: str = ""
    saves: Path | None = None
    """Where the game being run keeps its save files."""
    home: Path | None = None
    """The home folder of a sandboxed run, None for one that isn't."""
    env: dict[str, str] = field(default_factory=dict)
    """What this run tells the game."""
    strict: bool = False
    """Whether a step that fails ends the run. Godot's import may fail and the game still run."""
    output: Path | None = None
    """The file an export makes."""
    script: Path | None = None
    """The editor script of a "script" run."""
    built: Path | None = None
    """What a "build" run plays: the copy's program, or the folder of a web export."""
    temporary: list[Path] = field(default_factory=list)
    """What was put into the game's folder for this run, and goes when it ends."""
    folder: Path | None = None
    code: dict | None = None
    """Which code ran, from `builds.code`."""
    checks: dict[str, str] = field(default_factory=dict)
    """What the tests said about acceptance criteria, "ok" or "fail" by `task_list.check_key`."""
    process: subprocess.Popen | None = None
    exit_code: int | None = None
    done: bool = False
    stopped: threading.Event = field(default_factory=threading.Event)


lock = threading.Lock()
"""Held while the current run changes, and while one of its programs starts or is stopped."""


def shots_folder(project: Project) -> Path:
    if not project.folder:
        raise PlayError("Open a folder first")
    return project.folder / HOME / "shots"
