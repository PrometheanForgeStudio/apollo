"""LÖVE games. A game runs its own tests and simulation: `love . --test` and `love . --simulate`
must load tests/run_tests.lua or tests/simulate.lua from main.lua, and quit when done."""

import sys
from pathlib import Path

from prometheus.studio.play.engines.base import (
    EXPORT_TIMEOUT,
    SIMULATION_TIMEOUT,
    TEST_TIMEOUT,
)
from prometheus.studio.play.engines.command_line import CommandLine
from prometheus.studio.play.model import Run, Step
from prometheus.studio.projects import HOME

TESTS = "tests/run_tests.lua"
SIMULATION = "tests/simulate.lua"


class Love(CommandLine):
    id = "love"
    missing = "LÖVE isn't installed on the server (or set APOLLO_LOVE)"

    @classmethod
    def claims(cls, folder: Path) -> bool:
        return (folder / "main.lua").is_file()

    def has_tests(self, folder: Path) -> bool:
        return (folder / TESTS).is_file()

    def has_simulation(self, folder: Path) -> bool:
        return (folder / SIMULATION).is_file()

    def presets(self, folder: Path) -> list[dict]:
        return [{"name": "love", "platform": "LÖVE", "file": "game.love"}]

    def steps(self, run: Run, folder: Path, data_dir: Path) -> list[Step]:
        if run.kind == "tests":
            return [([self.program, ".", "--test"], TEST_TIMEOUT)]
        if run.kind == "simulate":
            return [([self.program, ".", "--simulate"], SIMULATION_TIMEOUT)]
        # A .love file is a zip of the game, without Apollo's folder and hidden files. A link
        # is left out: it could pack what isn't the game's.
        parts = sorted(
            p.name
            for p in folder.iterdir()
            if p.name != HOME and not p.name.startswith(".") and not p.is_symlink()
        )
        pack = [sys.executable, "-I", "-m", "zipfile", "-c", str(run.output), *parts]
        return [(pack, EXPORT_TIMEOUT)]
