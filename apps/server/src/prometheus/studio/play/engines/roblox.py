"""Roblox games kept as a Rojo project. Rojo builds the place file; running it needs Roblox
Studio, which Apollo doesn't drive."""

from pathlib import Path

from prometheus.studio.play.engines.base import EXPORT_TIMEOUT
from prometheus.studio.play.engines.command_line import CommandLine
from prometheus.studio.play.model import Run, Step

PROJECT = "default.project.json"


class Roblox(CommandLine):
    id = "roblox"
    missing = "Rojo isn't installed on the server (or set APOLLO_ROJO)"

    @classmethod
    def claims(cls, folder: Path) -> bool:
        return (folder / PROJECT).is_file()

    def presets(self, folder: Path) -> list[dict]:
        return [{"name": "place", "platform": "Roblox", "file": "game.rbxl"}]

    def steps(self, run: Run, folder: Path, data_dir: Path) -> list[Step]:
        return [([self.program, "build", PROJECT, "--output", str(run.output)], EXPORT_TIMEOUT)]
