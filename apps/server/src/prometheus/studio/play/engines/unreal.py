"""Unreal games."""

import contextlib
import hashlib
import os
from pathlib import Path

from prometheus.studio.play.engines.base import (
    EXPORT_TIMEOUT,
    HOST,
    SCRIPT_TIMEOUT,
    TEST_TIMEOUT,
    Engine,
)
from prometheus.studio.play.model import Run, Step

UNREAL_CAPTURE = Path(__file__).parents[2] / "unreal_capture"


def _uproject(folder: Path) -> Path | None:
    return next(iter(sorted(folder.glob("*.uproject"))), None)


def _capture_built(out: Path) -> bool:
    return any((out / "Binaries" / HOST).glob("*ApolloCapture*"))


def _capture_dir(data_dir: Path, editor: Path) -> Path:
    """Where Apollo's capture plugin is built, for this engine and this source."""
    source = sorted(p for p in UNREAL_CAPTURE.rglob("*") if p.is_file())
    digest = hashlib.sha256(b"".join(p.read_bytes() for p in source))
    with contextlib.suppress(OSError):
        digest.update((editor.parents[2] / "Build" / "Build.version").read_bytes())
    return data_dir / "studio" / "unreal-capture" / digest.hexdigest()[:12]


class Unreal(Engine):
    id = "unreal"
    missing = "Unreal Engine isn't installed on the server (or set APOLLO_UNREAL)"
    script_suffix = "py"
    strict = True

    @classmethod
    def claims(cls, folder: Path) -> bool:
        return _uproject(folder) is not None

    def has_tests(self, folder: Path) -> bool:
        return (folder / "Source").is_dir()

    def presets(self, folder: Path) -> list[dict]:
        return [{"name": HOST, "platform": HOST, "file": _uproject(folder).stem}]

    def steps(self, run: Run, folder: Path, data_dir: Path) -> list[Step]:
        editor = Path(self.program)
        # <root>/Engine/Binaries/<platform>/UnrealEditor
        tools = editor.parents[2] / "Build" / "BatchFiles"
        project = _uproject(folder)
        script = (lambda name: str(tools / f"{name}.bat")) if os.name == "nt" else None
        if run.kind == "export":
            uat = script("RunUAT") if script else str(tools / "RunUAT.sh")
            package = [uat, "BuildCookRun", f"-project={project}", f"-platform={HOST}"]
            package += [
                "-clientconfig=Development",
                "-build",
                "-cook",
                "-stage",
                "-pak",
                "-package",
                "-archive",
            ]
            package += [f"-archivedirectory={run.output.parent}", "-unattended", "-utf8output"]
            return [(package, EXPORT_TIMEOUT)]
        commandlet = editor.with_name(editor.name.replace("UnrealEditor", "UnrealEditor-Cmd"))
        steps: list[Step] = []
        if (folder / "Source").is_dir():
            # C++ is compiled before the editor can load it.
            build = script("Build") if script else str(tools / HOST / "Build.sh")
            compile_ = [build, f"{project.stem}Editor", HOST, "Development", f"-project={project}"]
            steps.append((compile_, EXPORT_TIMEOUT))
        if run.kind == "script":
            python = [str(commandlet), str(project), "-run=pythonscript", f"-script={run.script}"]
            python += ["-EnablePlugins=PythonScriptPlugin", "-unattended", "-nullrhi", "-stdout"]
            python.append("-FullStdOutLogOutput")  # or the script's own lines are left out
            steps.append(([*python, f"-userdir={run.saves}/"], SCRIPT_TIMEOUT))
            return steps
        if run.kind == "tests":
            tests = [str(commandlet), str(project), "-ExecCmds=Automation RunTests Project.;Quit"]
            tests += ["-unattended", "-nullrhi", "-nosplash", "-stdout", f"-userdir={run.saves}/"]
            steps.append((tests, TEST_TIMEOUT))
            return steps
        # The plugin that pictures and plays the game, built once for each engine version.
        capture = _capture_dir(data_dir, editor)
        if not _capture_built(capture):
            uat = script("RunUAT") if script else str(tools / "RunUAT.sh")
            build = [uat, "BuildPlugin", f"-Plugin={UNREAL_CAPTURE / 'ApolloCapture.uplugin'}"]
            build += [f"-Package={capture}", "-NoTargetPlatforms"]
            steps.append((build, EXPORT_TIMEOUT))
        # On macOS the plain program relaunches the one in the app bundle, out of Stop's reach.
        bundled = editor.parent / f"{editor.name}.app" / "Contents" / "MacOS" / editor.name
        program = bundled if bundled.is_file() else editor
        game = [str(program), str(project), "-game", "-windowed", "-ResX=1280", "-ResY=720"]
        game.append(f"-userdir={run.saves}/")
        game += [f"-PLUGIN={capture / 'ApolloCapture.uplugin'}", "-EnablePlugins=ApolloCapture"]
        if os.environ.get("APOLLO_HEADLESS"):
            game.append("-RenderOffScreen")
        steps.append(([*game, "-log", "-stdout"], None))
        return steps
