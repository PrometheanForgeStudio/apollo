"""pygame games. They are run with the game's own virtual environment when it has one."""

import sys
from pathlib import Path

from prometheus.studio.play.engines.base import SIMULATION_TIMEOUT, TEST_TIMEOUT
from prometheus.studio.play.engines.command_line import CommandLine, text
from prometheus.studio.play.model import Run, Step

SIMULATION = "tests/simulate.py"


class Pygame(CommandLine):
    id = "pygame"
    missing = "Python isn't installed on the server (or set APOLLO_GAME_PYTHON)"

    @classmethod
    def claims(cls, folder: Path) -> bool:
        files = ("requirements.txt", "pyproject.toml")
        return any("pygame" in text(folder / f).lower() for f in files)

    def has_tests(self, folder: Path) -> bool:
        return any((folder / "tests").glob("test*.py"))

    def has_simulation(self, folder: Path) -> bool:
        return (folder / SIMULATION).is_file()

    def _python(self, folder: Path) -> str:
        own = folder / ".venv" / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
        return str(own) if own.is_file() else self.program

    def steps(self, run: Run, folder: Path, data_dir: Path) -> list[Step]:
        python = self._python(folder)
        if run.kind == "simulate":
            return [([python, "-m", "tests.simulate"], SIMULATION_TIMEOUT)]
        return [([python, "-m", "unittest", "discover", "-s", "tests"], TEST_TIMEOUT)]
