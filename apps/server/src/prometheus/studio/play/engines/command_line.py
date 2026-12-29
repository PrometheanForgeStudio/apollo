"""Engines Apollo runs by their command-line tools: tests, simulations and exports. It can't show
or play their games."""

from pathlib import Path
from typing import ClassVar

from prometheus.studio.play.engines.base import Engine


def text(path: Path) -> str:
    try:
        return path.read_text("utf-8", errors="replace")
    except OSError:
        return ""


class CommandLine(Engine):
    live = False
    in_game_folder = True
    strict = True
    host_preset: ClassVar[str] = "host"
    """The name of the one export preset: a build for this machine."""

    def has_tests(self, folder: Path) -> bool:
        return False

    def presets(self, folder: Path) -> list[dict]:
        return []
