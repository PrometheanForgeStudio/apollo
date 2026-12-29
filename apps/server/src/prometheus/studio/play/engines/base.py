"""What Apollo asks of an engine, with the answers most engines share."""

import sys
from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar, Self

from prometheus.studio.play.model import Run, Step

IMPORT_TIMEOUT = 600
EXPORT_TIMEOUT = 3600
TEST_TIMEOUT = 600
SIMULATION_TIMEOUT = 1800
SCRIPT_TIMEOUT = 900
SCRIPTED = ("tests", "simulate", "script")
"""Godot runs a script to its end in these."""
HOST = {"darwin": "Mac", "win32": "Win64"}.get(sys.platform, "Linux")
"""The platform Unreal builds for on this machine."""


@dataclass
class Access:
    """What a sandboxed run may reach."""

    read: list[Path]
    write: list[Path]
    home: Path
    window: bool = False
    """Whether it opens a window."""


@dataclass(frozen=True)
class Engine:
    """One engine's way of running a game. `program` is what runs it on this machine."""

    program: str | None = None

    id: ClassVar[str]
    """What the pipeline calls the engine."""
    missing: ClassVar[str]
    """Said when what runs the engine isn't installed."""
    script_suffix: ClassVar[str | None] = None
    """What an editor script is written in; None without an editor to script."""
    installs: ClassVar[bool] = False
    """Whether the game has packages to install."""
    plays_builds: ClassVar[bool] = False
    """Whether Apollo plays an exported build."""
    live: ClassVar[bool] = True
    """Whether Apollo can start the game, show it and play it."""
    in_game_folder: ClassVar[bool] = False
    """Whether its programs expect to be started in the game's folder."""
    strict: ClassVar[bool] = False
    """Whether a step that fails ends the run."""
    keeps_saves_apart: ClassVar[bool] = False
    """Whether a run's save files are moved by the environment."""
    sandbox_kinds: ClassVar[tuple[str, ...]] = ()
    """What runs a game's code sandboxed on macOS, on a branch or not."""

    @classmethod
    def locate(cls, found: dict) -> Self:
        """From what the pipeline found of the game's engine."""
        return cls(found.get("program"))

    @classmethod
    def claims(cls, folder: Path) -> bool:
        """Whether the folder holds a game of this engine."""
        return False

    def ready(self) -> bool:
        return bool(self.program)

    def has_tests(self, folder: Path) -> bool:
        raise NotImplementedError

    def has_simulation(self, folder: Path) -> bool:
        """Whether the game can play itself many times over, for balancing."""
        return False

    def presets(self, folder: Path) -> list[dict]:
        raise NotImplementedError

    def check_script(self, folder: Path) -> None:
        """Refuse an editor script the game has no room for."""

    def place_script(self, run: Run, work: Path) -> None:
        """Say where the editor script of this run goes."""
        run.script = work / f"script.{self.script_suffix}"

    def check_playable(self, preset: dict, output: Path) -> None:
        """Refuse an export that can't be played on this machine."""

    def load_build(self, run: Run, export: Path, work: Path) -> None:
        """Get a finished export ready to be played."""
        run.built = export.parent

    def steps(self, run: Run, folder: Path, data_dir: Path) -> list[Step]:
        """What to run, in order, each with the longest it may take."""
        raise NotImplementedError

    def clean(self, run: Run) -> None:
        """Remove what an earlier run left that would pass for this one's."""

    def test_failures(self, run: Run) -> str:
        """What the log doesn't say about failed tests."""
        return ""

    def script_failed(self, run: Run, start: int) -> bool:
        """Whether a script of the game failed in what the log holds from `start`."""
        return False

    def access(self, run: Run, data_dir: Path, shots: Path, access: Access) -> bool:
        """Add what this engine's sandboxed run needs. False when it can't be sandboxed."""
        return True
