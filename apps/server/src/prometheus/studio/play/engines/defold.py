"""Defold games, built with bob, Defold's command-line builder. Defold has no test runner, so
Apollo only builds them."""

import shutil
from pathlib import Path

from prometheus.studio.play.engines.base import EXPORT_TIMEOUT, HOST
from prometheus.studio.play.engines.command_line import CommandLine
from prometheus.studio.play.model import Run, Step

_PLATFORM = {"Mac": "arm64-macos", "Win64": "x86_64-win32"}.get(HOST, "x86_64-linux")


class Defold(CommandLine):
    id = "defold"
    missing = "Defold's bob.jar and Java aren't both set up (set APOLLO_BOB to bob.jar)"

    @classmethod
    def claims(cls, folder: Path) -> bool:
        return (folder / "game.project").is_file()

    def ready(self) -> bool:
        return bool(self.program and shutil.which("java"))

    def presets(self, folder: Path) -> list[dict]:
        return [{"name": self.host_preset, "platform": HOST, "file": "bundle"}]

    def steps(self, run: Run, folder: Path, data_dir: Path) -> list[Step]:
        bob = [shutil.which("java"), "-jar", self.program, "--root", ".", "--archive"]
        bob += ["--platform", _PLATFORM, "--bundle-output", str(run.output)]
        return [([*bob, "resolve", "build", "bundle"], EXPORT_TIMEOUT)]
