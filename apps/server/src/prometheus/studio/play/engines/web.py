"""Web games: three.js built with Vite."""

import json
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Self

from prometheus.studio.play.engines.base import (
    EXPORT_TIMEOUT,
    IMPORT_TIMEOUT,
    SIMULATION_TIMEOUT,
    TEST_TIMEOUT,
    Access,
    Engine,
)
from prometheus.studio.play.model import Run, Step

WEB_CAPTURE = Path(__file__).parents[2] / "web_capture.mjs"


def _package(folder: Path) -> dict:
    try:
        found = json.loads((folder / "package.json").read_text("utf-8"))
    except (OSError, ValueError):
        return {}
    return found if isinstance(found, dict) else {}


@dataclass(frozen=True)
class Web(Engine):
    npm: str | None = None

    id = "threejs"
    missing = "Node.js isn't installed on the server"
    installs = True
    plays_builds = True
    sandbox_kinds = ("tests", "simulate", "export")

    @classmethod
    def locate(cls, found: dict) -> Self:
        return cls(shutil.which("node"), npm=shutil.which("npm"))

    @classmethod
    def claims(cls, folder: Path) -> bool:
        return not (folder / "project.godot").is_file() and (folder / "package.json").is_file()

    def ready(self) -> bool:
        return bool(self.program and self.npm)

    def has_tests(self, folder: Path) -> bool:
        return bool((_package(folder).get("scripts") or {}).get("test"))

    def has_simulation(self, folder: Path) -> bool:
        return bool((_package(folder).get("scripts") or {}).get("simulate"))

    def presets(self, folder: Path) -> list[dict]:
        if (_package(folder).get("scripts") or {}).get("build"):
            return [{"name": "web", "platform": "Web", "file": "index.html"}]
        return []

    def steps(self, run: Run, folder: Path, data_dir: Path) -> list[Step]:
        npm = [self.npm, "--prefix", str(folder)]
        if run.kind == "install":
            return [([*npm, "install", "--no-fund", "--no-audit"], IMPORT_TIMEOUT)]
        if run.kind == "tests":
            return [([*npm, "test"], TEST_TIMEOUT)]
        if run.kind == "simulate":
            return [([*npm, "run", "simulate"], SIMULATION_TIMEOUT)]
        if run.kind == "export":
            out = f"--outDir={run.output.parent}"
            return [([*npm, "run", "build", "--", out, "--emptyOutDir"], EXPORT_TIMEOUT)]
        built = [str(run.built)] if run.kind == "build" else []
        return [([self.program, str(WEB_CAPTURE), str(folder), *built], None)]

    def access(self, run: Run, data_dir: Path, shots: Path, access: Access) -> bool:
        # Node often lives in the person's home, where nothing else may be read.
        node = Path(self.program).resolve().parents[1]
        if not Path.home().resolve().is_relative_to(node):
            access.read.append(node)
        return True
