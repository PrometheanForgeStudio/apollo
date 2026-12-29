"""Ebitengine games, in Go."""

from pathlib import Path

from prometheus.studio.play.engines.base import (
    EXPORT_TIMEOUT,
    HOST,
    SIMULATION_TIMEOUT,
    TEST_TIMEOUT,
)
from prometheus.studio.play.engines.command_line import CommandLine, text
from prometheus.studio.play.model import Run, Step

SIMULATION = "cmd/simulate/main.go"


class Ebitengine(CommandLine):
    id = "ebitengine"
    missing = "Go isn't installed on the server (or set APOLLO_GO)"

    @classmethod
    def claims(cls, folder: Path) -> bool:
        return "github.com/hajimehoshi/ebiten" in text(folder / "go.mod")

    def has_tests(self, folder: Path) -> bool:
        return any(folder.rglob("*_test.go"))

    def has_simulation(self, folder: Path) -> bool:
        return (folder / SIMULATION).is_file()

    def presets(self, folder: Path) -> list[dict]:
        file = "game.exe" if HOST == "Win64" else "game"
        return [{"name": self.host_preset, "platform": HOST, "file": file}]

    def steps(self, run: Run, folder: Path, data_dir: Path) -> list[Step]:
        if run.kind == "tests":
            return [([self.program, "test", "./..."], TEST_TIMEOUT)]
        if run.kind == "simulate":
            return [([self.program, "run", "./cmd/simulate"], SIMULATION_TIMEOUT)]
        return [([self.program, "build", "-o", str(run.output), "."], EXPORT_TIMEOUT)]
