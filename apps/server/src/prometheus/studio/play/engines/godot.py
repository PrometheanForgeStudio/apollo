"""Godot games."""

import json
import plistlib
import re
import shutil
import subprocess
import sys
from pathlib import Path

from prometheus.studio.play.engines.base import (
    EXPORT_TIMEOUT,
    IMPORT_TIMEOUT,
    SCRIPT_TIMEOUT,
    SCRIPTED,
    SIMULATION_TIMEOUT,
    TEST_TIMEOUT,
    Access,
    Engine,
)
from prometheus.studio.play.logs import printed
from prometheus.studio.play.model import PlayError, Run, Step

_STUDIO = Path(__file__).parents[2]
CAPTURE = _STUDIO / "godot_capture.gd"
CAPTURE_NODE = _STUDIO / "godot_capture_node.gd"
TESTS = "tests/run_tests.gd"
SIMULATION = "tests/simulate.gd"
PRESETS = "export_presets.cfg"
# Godot goes on after a script fails to load or run, and a test runner can then end well.
_SCRIPT_ERROR = re.compile(r"^SCRIPT ERROR:", re.MULTILINE)
_PRESET_VALUE = re.compile(r'(name|platform|export_path)="(.*)"')
SANDBOXED_EXPORTS = ("Web", "Linux", "Linux/X11", "Windows Desktop", "macOS")
"""The Godot platforms whose export needs only the export templates. Others need SDKs or keys."""
HOST_PRESETS = {"darwin": ("macOS",), "win32": ("Windows Desktop",)}.get(
    sys.platform, ("Linux", "Linux/X11")
)
"""The Godot platforms whose builds run on this machine."""


def _copy_build(output: Path, to: Path) -> Path:
    """A throwaway copy of a Godot export that loads Apollo's capture script, and its program.
    The export itself is not changed."""
    shutil.rmtree(to, ignore_errors=True)
    to.mkdir(parents=True)
    if output.suffix == ".zip":
        subprocess.run(["/usr/bin/ditto", "-x", "-k", str(output), str(to)], check=True)
    elif output.is_dir():
        shutil.copytree(output, to / output.name, symlinks=True)
    else:
        # A program with its pack and libraries beside it.
        shutil.copytree(output.parent, to, symlinks=True, dirs_exist_ok=True)
    if sys.platform == "darwin":
        app = next(to.glob("*.app"), None)
        if not app:
            raise PlayError("The export holds no app")
        info = plistlib.loads((app / "Contents" / "Info.plist").read_bytes())
        program = app / "Contents" / "MacOS" / info["CFBundleExecutable"]
    else:
        program = to / output.name
    # Godot reads this beside its program and adds it to the project's settings.
    node = json.dumps(f"*{CAPTURE_NODE.as_posix()}")
    override = program.parent / "override.cfg"
    if override.is_symlink():
        override.unlink()
    with override.open("a", encoding="utf-8") as out:
        # A release build would otherwise lose what it printed when it is stopped.
        out.write("\n[application]\nrun/flush_stdout_on_print=true\n")
        out.write(f"\n[autoload]\nApolloCapture={node}\n")
    return program


def _export_home(data_dir: Path) -> Path:
    """A new home folder that holds only the way to the person's export templates."""
    home = data_dir / "studio" / "export-home"
    shutil.rmtree(home, ignore_errors=True)  # removes the link, not what it leads to
    templates = Path("Library/Application Support/Godot/export_templates")
    (home / templates).parent.mkdir(parents=True)
    (home / templates).symlink_to(Path.home() / templates)
    return home


class Godot(Engine):
    id = "godot"
    missing = "Godot isn't installed on the server (or set APOLLO_GODOT)"
    script_suffix = "gd"
    plays_builds = True
    keeps_saves_apart = True
    sandbox_kinds = (*SCRIPTED, "game", "build", "export")

    def has_tests(self, folder: Path) -> bool:
        return (folder / TESTS).is_file()

    def has_simulation(self, folder: Path) -> bool:
        return (folder / SIMULATION).is_file()

    def presets(self, folder: Path) -> list[dict]:
        try:
            text = (folder / PRESETS).read_text("utf-8", errors="replace")
        except OSError:
            return []
        found: list[dict] = []
        current: dict | None = None
        for line in text.splitlines():
            if line.startswith("["):
                current = {} if re.fullmatch(r"\[preset\.\d+\]", line) else None
                if current is not None:
                    found.append(current)
            elif current is not None and (match := _PRESET_VALUE.fullmatch(line)):
                current[match[1]] = match[2]
        return [
            {
                "name": p["name"],
                "platform": p.get("platform", ""),
                # Only the file's name: the preset says what kind of file, Apollo says where.
                "file": p.get("export_path", "").replace("\\", "/").rsplit("/", 1)[-1],
            }
            for p in found
            if p.get("name")
        ]

    def check_playable(self, preset: dict, output: Path) -> None:
        if preset["platform"] not in HOST_PRESETS:
            raise PlayError(f"This machine can't run a {preset['platform']} build")
        if sys.platform == "darwin" and output.suffix not in (".app", ".zip"):
            raise PlayError("Apollo plays a macOS build exported as .app or .zip")

    def load_build(self, run: Run, export: Path, work: Path) -> None:
        try:
            run.built = _copy_build(export, work / "built")
        except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
            raise PlayError(f"Couldn't copy the build: {exc}") from None
        run.folder = work / "built"

    def steps(self, run: Run, folder: Path, data_dir: Path) -> list[Step]:
        if run.kind == "build":
            return [([str(run.built)], None)]
        program = self.program
        base = [program, "--path", str(folder)]
        # A new copy of a game has nothing imported yet, and an agent may have added assets.
        prepare = ([*base, "--headless", "--import"], IMPORT_TIMEOUT)
        if run.kind == "tests":
            return [prepare, ([*base, "--headless", "--script", f"res://{TESTS}"], TEST_TIMEOUT)]
        if run.kind == "simulate":
            simulate = [*base, "--headless", "--script", f"res://{SIMULATION}"]
            return [prepare, (simulate, SIMULATION_TIMEOUT)]
        if run.kind == "script":
            return [prepare, ([*base, "--headless", "--script", str(run.script)], SCRIPT_TIMEOUT)]
        if run.kind == "export":
            export = [*base, "--headless", "--export-release", run.preset, str(run.output)]
            return [prepare, (export, EXPORT_TIMEOUT)]
        return [prepare, ([*base, "--script", str(CAPTURE)], None)]

    def script_failed(self, run: Run, start: int) -> bool:
        if not run.folder or not (run.folder / "project.godot").is_file():
            return False
        return bool(_SCRIPT_ERROR.search(printed(run, start)))

    def access(self, run: Run, data_dir: Path, shots: Path, access: Access) -> bool:
        if run.kind == "export":
            platform = next(
                p["platform"] for p in self.presets(run.folder) if p["name"] == run.preset
            )
            if platform not in SANDBOXED_EXPORTS:
                return False
            access.home = _export_home(data_dir)
            access.read.append(Path.home() / "Library/Application Support/Godot/export_templates")
        if run.kind in ("game", "build"):
            access.window = True
            access.read += [CAPTURE, CAPTURE_NODE]
            access.write.append(run.request.parent)
            # A link in the game must not lead the game's writes out of it.
            if shots.resolve().is_relative_to(shots.parents[1].resolve()):
                shots.mkdir(parents=True, exist_ok=True)
                access.write.append(shots)
        return True
