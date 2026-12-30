"""Bevy games, built with Cargo."""

import re
import sys
from pathlib import Path

from prometheus.studio.play.engines.base import (
    EXPORT_TIMEOUT,
    HOST,
    SIMULATION_TIMEOUT,
    TEST_TIMEOUT,
)
from prometheus.studio.play.engines.command_line import CommandLine, text
from prometheus.studio.play.model import Run, Step

SIMULATION = "examples/simulate.rs"
_BEVY = re.compile(r"^\s*(bevy\s*=|\[[^\]]*dependencies\.bevy\])", re.MULTILINE)


class Bevy(CommandLine):
    id = "bevy"
    missing = "Cargo isn't installed on the server (or set APOLLO_CARGO)"

    @classmethod
    def claims(cls, folder: Path) -> bool:
        return bool(_BEVY.search(text(folder / "Cargo.toml")))

    def has_tests(self, folder: Path) -> bool:
        if any((folder / "tests").glob("*.rs")):
            return True
        return any("#[test]" in text(p) for p in (folder / "src").rglob("*.rs"))

    def has_simulation(self, folder: Path) -> bool:
        return (folder / SIMULATION).is_file()

    def presets(self, folder: Path) -> list[dict]:
        name = re.search(r'^name\s*=\s*"([\w-]+)"', text(folder / "Cargo.toml"), re.MULTILINE)
        if not name:
            return []
        file = f"{name[1]}.exe" if HOST == "Win64" else name[1]
        return [{"name": self.host_preset, "platform": HOST, "file": file}]

    def steps(self, run: Run, folder: Path, data_dir: Path) -> list[Step]:
        if run.kind == "tests":
            return [([self.program, "test"], TEST_TIMEOUT)]
        if run.kind == "simulate":
            simulate = [self.program, "run", "--release", "--example", "simulate"]
            return [(simulate, SIMULATION_TIMEOUT)]
        # The game's own target folder keeps what is compiled from one export to the next.
        target = folder / "target"
        build = [self.program, "build", "--release", "--target-dir", str(target)]
        made = target / "release" / run.output.name
        copy = "import shutil, sys; shutil.copy2(sys.argv[1], sys.argv[2])"
        return [
            (build, EXPORT_TIMEOUT),
            ([sys.executable, "-I", "-c", copy, str(made), str(run.output)], EXPORT_TIMEOUT),
        ]
