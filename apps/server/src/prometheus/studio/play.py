"""Run the game, or a task's branch of it: its log, a picture of it, its tests and its export.

Godot games, three.js games built with Vite, Unreal games and Unity games. A Unity game is built
into a player from Apollo's own copy of the project, which holds the capture script.

A run from Apollo keeps its own save files in `<data dir>/studio/saves/<project>`, so trying a
game never touches the save of the person who plays it.

One run at a time, held by this server process. The log is in `<data dir>/studio/play/`,
pictures in the project's `apollo/shots/`,
exported builds in `<data dir>/studio/exports/`.
"""

import contextlib
import hashlib
import json
import logging
import os
import plistlib
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
import uuid
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from prometheus import processes
from prometheus.studio import builds, overview
from prometheus.studio.env import pipeline_settings
from prometheus.studio.pipeline import run_json
from prometheus.studio.projects import HOME, Project

log = logging.getLogger(__name__)

CAPTURE = Path(__file__).with_name("godot_capture.gd")
CAPTURE_NODE = Path(__file__).with_name("godot_capture_node.gd")
WEB_CAPTURE = Path(__file__).with_name("web_capture.mjs")
UNREAL_CAPTURE = Path(__file__).with_name("unreal_capture")
UNITY_RUN = Path(__file__).with_name("unity_run.py")
TESTS = "tests/run_tests.gd"
SIMULATION = "tests/simulate.gd"
PRESETS = "export_presets.cfg"
IMPORT_TIMEOUT = 600
EXPORT_TIMEOUT = 3600
TEST_TIMEOUT = 600
QUIET_AFTER_ERROR = 30
SHOT_TIMEOUT = 15
MAX_EVENTS = 50
MAX_PLAY_SECONDS = 60
MAX_SPEED = 4
SIMULATION_TIMEOUT = 1800
SCRIPT_TIMEOUT = 900
MAX_SCRIPT = 100_000
SCRIPTS = {"godot": "gd", "unreal": "py", "unity": "cs"}
"""The engines whose editor runs a script, and what it is written in."""
TAIL_BYTES = 40_000
SHOT_NAME = re.compile(r"\d{8}-\d{6}-[0-9a-f]{4}\.png")
_ERROR = re.compile(r"^(?:SCRIPT |USER SCRIPT |USER )?(?:ERROR|Parse Error)\b", re.MULTILINE)
# Godot goes on after a script fails to load or run, and a test runner can then end well.
_SCRIPT_ERROR = re.compile(r"^SCRIPT ERROR:", re.MULTILINE)
# A test's word on one acceptance criterion. Not anchored: Unreal puts its own words before it.
# The list an agent reads shows keys in brackets, so one may print them that way.
_CHECK = re.compile(r"APOLLO-CHECK \[?([0-9a-f]{8})\]? (ok|fail)\b")
_PRESET_VALUE = re.compile(r'(name|platform|export_path)="(.*)"')
_COLOUR = re.compile(r"\x1b\[[0-9;]*m")
# Said by every sandboxed run: Godot looks for certificates it has no network to use.
_NO_CERTIFICATES = re.compile(r'^ERROR: Condition "ret != noErr".*\n +at: get_system_ca_.*\n', re.M)
# A sandboxed build's app asks for system services it may not have, and macOS says so hundreds of
# times: enough to push the game's own lines out of the log that is shown.
_REFUSED = re.compile(
    r"^\d{4}-\d\d-\d\d [\d:.]+ [^\n]*\[\d+:\d+\] [^\n]*Connection [Ii]nvalid[^\n]*\n", re.M
)
# Godot's import progress: hundreds of lines that hide the game's own.
_BLANKS = re.compile(r"\n{3,}")
_PROGRESS = re.compile(r"^\[ *(?:\d+%|DONE) *\] .*\n", re.MULTILINE)
SCRIPTED = ("tests", "simulate", "script")
"""Godot runs a script to its end in these."""
SANDBOXED = {
    "godot": (*SCRIPTED, "game", "build", "export"),
    "threejs": ("tests", "simulate", "export"),
}
"""What runs a game's code sandboxed on macOS, on a branch or not, by engine."""
SANDBOXED_EXPORTS = ("Web", "Linux", "Linux/X11", "Windows Desktop", "macOS")
"""The Godot platforms whose export needs only the export templates. Others need SDKs or keys."""
HOST_PRESETS = {"darwin": ("macOS",), "win32": ("Windows Desktop",)}.get(
    sys.platform, ("Linux", "Linux/X11")
)
"""The Godot platforms whose builds run on this machine."""
_ENV = ("TMPDIR", "TEMP", "DISPLAY", "XAUTHORITY", "WAYLAND_DISPLAY", "XDG_RUNTIME_DIR")
_ENV += ("XDG_CONFIG_HOME",)
_ENV += ("XDG_DATA_HOME", "SystemRoot", "APPDATA", "LOCALAPPDATA", "USERPROFILE", "APOLLO_HEADLESS")


Step = tuple[list[str], float | None]
"""A program to run, and the longest it may take."""


class PlayError(ValueError):
    pass


@dataclass
class Run:
    kind: str
    """game, build (an export being played), tests, simulate, script, export or install."""
    project: str
    build: str | None
    log: Path
    request: Path
    """Where a picture is asked for."""
    inputs: Path
    """Where input for the game is left."""
    preset: str = ""
    saves: Path | None = None
    """Where the game being run keeps its save files."""
    home: Path | None = None
    """The home folder of a sandboxed run, None for one that isn't."""
    env: dict[str, str] = field(default_factory=dict)
    """What this run tells the game."""
    strict: bool = False
    """Whether a step that fails ends the run. Godot's import may fail and the game still run."""
    output: Path | None = None
    """The file an export makes."""
    script: Path | None = None
    """The editor script of a "script" run."""
    built: Path | None = None
    """What a "build" run plays: the copy's program, or the folder of a web export."""
    temporary: list[Path] = field(default_factory=list)
    """What was put into the game's folder for this run, and goes when it ends."""
    folder: Path | None = None
    code: dict | None = None
    """Which code ran, from `builds.code`."""
    checks: dict[str, str] = field(default_factory=dict)
    """What the tests said about acceptance criteria, "ok" or "fail" by `overview.check_key`."""
    process: subprocess.Popen | None = None
    exit_code: int | None = None
    done: bool = False
    stopped: threading.Event = field(default_factory=threading.Event)


_runs: dict[Path, Run] = {}
_lock = threading.Lock()


def _kill(process: subprocess.Popen) -> None:
    """The program and whatever it started."""
    if process.poll() is not None:
        return
    if hasattr(os, "killpg"):
        with contextlib.suppress(ProcessLookupError, PermissionError):
            os.killpg(process.pid, signal.SIGKILL)
    else:
        process.kill()


def _engine(project: Project) -> dict:
    found = run_json(project, "asset", "engine")
    engine = (found.get("engine") or {}).get("id")
    if engine == "godot":
        return {"id": engine, "program": found.get("program")}
    if engine == "threejs":
        return {"id": engine, "program": shutil.which("node"), "npm": shutil.which("npm")}
    if engine in ("unreal", "unity"):
        return {"id": engine, "program": found.get("program")}
    raise PlayError("Apollo can't run this engine's games yet")


def program(project: Project) -> str | None:
    """The program that runs this game."""
    return _engine(project)["program"]


def _uproject(folder: Path) -> Path | None:
    return next(iter(sorted(folder.glob("*.uproject"))), None)


HOST = {"darwin": "Mac", "win32": "Win64"}.get(sys.platform, "Linux")
"""The platform Unreal builds for on this machine."""


def _package(folder: Path) -> dict:
    try:
        found = json.loads((folder / "package.json").read_text("utf-8"))
    except (OSError, ValueError):
        return {}
    return found if isinstance(found, dict) else {}


def _is_web(folder: Path) -> bool:
    return not (folder / "project.godot").is_file() and (folder / "package.json").is_file()


def _is_unity(folder: Path) -> bool:
    return (folder / "ProjectSettings" / "ProjectVersion.txt").is_file()


def has_tests(folder: Path) -> bool:
    if _is_unity(folder):
        return (folder / "Assets" / "Tests").is_dir()
    if _uproject(folder):
        return (folder / "Source").is_dir()
    if _is_web(folder):
        return bool((_package(folder).get("scripts") or {}).get("test"))
    return (folder / TESTS).is_file()


def has_simulation(folder: Path) -> bool:
    """Whether the game can play itself many times over, for balancing."""
    if _is_unity(folder) or _uproject(folder):
        return False
    if _is_web(folder):
        return bool((_package(folder).get("scripts") or {}).get("simulate"))
    return (folder / SIMULATION).is_file()


def needs_install(folder: Path) -> bool:
    return _is_web(folder) and not (folder / "node_modules").is_dir()


def _target(data_dir: Path, project: Project, build_id: str | None) -> Path:
    if not project.folder or not project.folder.is_dir():
        raise PlayError("Open a folder first")
    if not build_id:
        return project.folder
    build = builds.get(data_dir, project, build_id)
    copy = Path(build["worktree"])
    if build["status"] != "open" or not copy.is_dir():
        raise PlayError("That branch is closed")
    return copy


_UNITY_HOST = {"Mac": "-buildOSXUniversalPlayer", "Win64": "-buildWindows64Player"}
_UNITY_PLAYER = {"Mac": "game.app", "Win64": "game.exe"}
"""How Unity builds for this machine with no build profile, and what it then makes."""


def _unity_profile(folder: Path, name: str) -> Path:
    return folder / "Assets" / "Settings" / "Build Profiles" / f"{name}.asset"


def _unity_file(profile: str) -> str:
    """What a Unity build profile's output is called: some platforms insist on an extension."""
    name = profile.lower()
    return "game.exe" if "windows" in name else "game.app" if "mac" in name else "game"


def presets(folder: Path) -> list[dict]:
    """The export presets the game already has. Apollo keeps no list of platforms of its own.
    A web game has one: its build script. An Unreal game is packaged for this machine."""
    if _is_unity(folder):
        profiles = sorted((folder / "Assets" / "Settings" / "Build Profiles").glob("*.asset"))
        if not profiles:
            file = _UNITY_PLAYER.get(HOST, "game")
            return [{"name": HOST, "platform": HOST, "file": file}]
        return [{"name": p.stem, "platform": "", "file": _unity_file(p.stem)} for p in profiles]
    if project_file := _uproject(folder):
        return [{"name": HOST, "platform": HOST, "file": project_file.stem}]
    if _is_web(folder):
        if (_package(folder).get("scripts") or {}).get("build"):
            return [{"name": "web", "platform": "Web", "file": "index.html"}]
        return []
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


def _output(data_dir: Path, project: Project, folder: Path, name: str, build: str | None) -> Path:
    preset = next((p for p in presets(folder) if p["name"] == name), None)
    if not preset:
        raise PlayError(f"The game has no export preset called {name!r}")
    file = preset["file"]
    if file in ("", ".", ".."):
        raise PlayError(f"Give the preset {name!r} an export path in Godot: it names the file")
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "preset"
    place = f"{slug}-{build}" if build else slug
    return data_dir / "studio" / "exports" / project.name / place / file


def _marker(output: Path) -> Path:
    """Says that the export beside it ended well, and which code it holds."""
    return output.parent.with_name(f"{output.parent.name}.json")


def _exported(data_dir: Path, project: Project, folder: Path, name: str, build: str | None):
    """The export of a preset that can be played here, and the code it holds."""
    output = _output(data_dir, project, folder, name, build)
    preset = next(p for p in presets(folder) if p["name"] == name)
    if not _is_web(folder):
        if preset["platform"] not in HOST_PRESETS:
            raise PlayError(f"This machine can't run a {preset['platform']} build")
        if sys.platform == "darwin" and output.suffix not in (".app", ".zip"):
            raise PlayError("Apollo plays a macOS build exported as .app or .zip")
    try:
        code = json.loads(_marker(output).read_text("utf-8"))["code"]
    except (OSError, ValueError, KeyError):
        code = False
    if code is False or not _made(output):
        raise PlayError(f"Export {name!r} first: there is no finished build of it")
    return output, code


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


def _web_steps(run: Run, engine: dict, folder: Path) -> list[Step]:
    npm = [engine["npm"], "--prefix", str(folder)]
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
    return [([engine["program"], str(WEB_CAPTURE), str(folder), *built], None)]


def _capture_built(out: Path) -> bool:
    return any((out / "Binaries" / HOST).glob("*ApolloCapture*"))


def _capture_dir(data_dir: Path, editor: Path) -> Path:
    """Where Apollo's capture plugin is built, for this engine and this source."""
    source = sorted(p for p in UNREAL_CAPTURE.rglob("*") if p.is_file())
    digest = hashlib.sha256(b"".join(p.read_bytes() for p in source))
    with contextlib.suppress(OSError):
        digest.update((editor.parents[2] / "Build" / "Build.version").read_bytes())
    return data_dir / "studio" / "unreal-capture" / digest.hexdigest()[:12]


def _unreal_steps(run: Run, engine: dict, folder: Path, data_dir: Path) -> list[Step]:
    editor = Path(engine["program"])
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


def _unity_steps(run: Run, engine: dict, folder: Path, data_dir: Path) -> list[Step]:
    def editor(project: Path) -> list[str]:
        return [engine["program"], "-batchmode", "-projectPath", str(project), "-logFile", "-"]

    host = _UNITY_HOST.get(HOST, "-buildLinux64Player")
    if run.kind == "script":
        method = ["-quit", "-executeMethod", "ApolloScript.Run"]
        return [([*editor(folder), *method], SCRIPT_TIMEOUT)]
    if run.kind == "tests":
        # Never with -quit: the editor would leave before the tests end.
        results = _unity_results(run)
        tests = [*editor(folder), "-runTests", "-testPlatform", "EditMode"]
        return [([*tests, "-testResults", str(results)], TEST_TIMEOUT)]
    if run.kind == "export":
        profile = _unity_profile(folder, run.preset)
        chosen = (
            ["-activeBuildProfile", str(profile.relative_to(folder)), "-build", str(run.output)]
            if profile.is_file()
            else [host, str(run.output)]
        )
        return [([*editor(folder), "-quit", *chosen], EXPORT_TIMEOUT)]
    work = data_dir / "studio" / "unity" / run.project
    project, built = work / "project", work / "player" / _UNITY_PLAYER.get(HOST, "game")
    shutil.rmtree(built.parent, ignore_errors=True)
    helper = [sys.executable, "-I", str(UNITY_RUN)]
    window = ["-screen-fullscreen", "0", "-screen-width", "1280", "-screen-height", "720"]
    return [
        ([*helper, "copy", str(folder), str(project)], IMPORT_TIMEOUT),
        ([*editor(project), "-quit", host, str(built)], EXPORT_TIMEOUT),
        ([*helper, "play", str(built), *window, "-logFile", "-"], None),
    ]


def _unity_results(run: Run) -> Path:
    return run.log.with_name("unity-tests.xml")


def _unity_failures(run: Run) -> str:
    """Which tests failed and why: Unity says it only in the results file."""
    try:
        found = ET.parse(_unity_results(run)).getroot()
    except (OSError, ET.ParseError):
        return ""
    lines = [
        f"ERROR: {case.get('fullname')}: {(case.findtext('failure/message') or '').strip()[:1000]}"
        for case in found.iter("test-case")
        if case.get("result") == "Failed"
    ]
    total = f"Tests: {found.get('passed')} passed, {found.get('failed')} failed."
    return "\n".join(["", *lines[:50], total, ""])


def _steps(run: Run, engine: dict, folder: Path, data_dir: Path) -> list[Step]:
    """What to run, in order, each with the longest it may take."""
    if run.kind == "build" and engine["id"] == "godot":
        return [([str(run.built)], None)]
    if engine["id"] == "threejs":
        return _web_steps(run, engine, folder)
    if engine["id"] == "unreal":
        return _unreal_steps(run, engine, folder, data_dir)
    if engine["id"] == "unity":
        return _unity_steps(run, engine, folder, data_dir)
    program = engine["program"]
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


def _made(output: Path) -> bool:
    """Whether an export left something. Unreal names its files itself."""
    return output.exists() or any(output.parent.glob("*/*"))


def _results(data_dir: Path, project: Project) -> dict:
    try:
        found = json.loads((data_dir / "studio" / "play" / "results.json").read_text("utf-8"))
        return found.get(project.name, {})
    except (OSError, ValueError, AttributeError):
        return {}


def last_results(data_dir: Path, project: Project) -> dict:
    """The newest finished tests and export of the project, by kind."""
    return {k: r for k, r in _results(data_dir, project).items() if k != "branches"}


def branch_tests(data_dir: Path, project: Project, build_id: str) -> dict | None:
    """The newest finished tests of one branch, whatever ran elsewhere since."""
    return _results(data_dir, project).get("branches", {}).get(build_id)


def compared(results: dict, folder: Path) -> dict:
    """The results, each saying whether `folder` still holds the code it ran."""
    now = builds.code(folder) if any(r.get("code") for r in results.values()) else None
    return {
        kind: {**r, "current": r["code"]["tree"] == now["tree"] if r.get("code") and now else None}
        for kind, r in results.items()
    }


def criteria_states(criteria: list[str], result: dict | None) -> list[dict]:
    """Each criterion with what the tests said of it, from a result of `compared`. One that no test
    reported, or that was reported for other code than is there now, is not checked."""
    said = result.get("checks", {}) if result and result.get("current") else {}
    states = {"ok": "passed", "fail": "failed"}
    keyed = [(overview.check_key(c), c) for c in criteria]
    return [
        {"key": key, "criterion": c, "state": states.get(said.get(key), "unchecked")}
        for key, c in keyed
    ]


def task_checks(data_dir: Path, project: Project, items: list[dict]) -> dict[str, list[dict]]:
    """The criteria states of each task that has criteria: from its branch while it has one, and
    from the game's own tests otherwise."""
    wanted = [t for t in items if t.get("criteria")]
    if not wanted or not project.folder:
        return {}
    branches = builds.open_builds(data_dir, project)
    game = compared(last_results(data_dir, project), project.folder).get("tests")
    found = {}
    for task in wanted:
        result = game
        if build_id := branches.get(task["id"]):
            result = branch_tests(data_dir, project, build_id)
            copy = Path(builds.get(data_dir, project, build_id)["worktree"])
            result = compared({"tests": result}, copy)["tests"] if result else None
        found[task["id"]] = criteria_states(task["criteria"], result)
    return found


def _remember(run: Run) -> None:
    """Keep how tests and exports ended. Called by the one thread that drives the run."""
    if run.kind not in ("tests", "simulate", "export", "build") or run.exit_code is None:
        return
    path = run.log.with_name("results.json")
    try:
        found = json.loads(path.read_text("utf-8"))
    except (OSError, ValueError):
        found = {}
    at = datetime.now(UTC).isoformat(timespec="seconds")
    result = {"exit_code": run.exit_code, "at": at, "build": run.build, "code": run.code}
    if run.kind == "tests":
        result["checks"] = run.checks
    mine = found.setdefault(run.project, {})
    mine[run.kind] = result
    if run.kind == "tests" and run.build:
        mine.setdefault("branches", {})[run.build] = result
        # The log is in <data dir>/studio/play/.
        try:
            tail = run.log.read_bytes()[-builds.EVIDENCE_CHARS :].decode(errors="replace")
            builds.tested(run.log.parents[2], run.build, run.exit_code, tail)
        except (OSError, builds.BuildError):
            log.warning("couldn't count the test run", exc_info=True)
    try:
        path.write_text(json.dumps(found), "utf-8")
    except OSError:
        log.warning("couldn't keep the result", exc_info=True)


def _kept_apart(saves: Path) -> dict[str, str]:
    """What makes Godot keep the game's save files under `saves`: each system looks elsewhere.
    On Linux `HOME` stays: the window system finds its login file there."""
    name = {"darwin": "HOME", "win32": "APPDATA"}.get(sys.platform, "XDG_DATA_HOME")
    return {name: str(saves)}


def _printed(run: Run, start: int) -> str:
    """What the log holds from `start`, without colours."""
    with run.log.open("rb") as log_file:
        log_file.seek(start)
        text = log_file.read().decode("utf-8", errors="replace")
    return _COLOUR.sub("", text)


def _script_failed(run: Run, start: int) -> bool:
    """Whether a Godot game's script failed in what the log holds from `start`."""
    if not run.folder or not (run.folder / "project.godot").is_file():
        return False
    return bool(_SCRIPT_ERROR.search(_printed(run, start)))


class _Hung(Exception):
    """A Godot script failed and nothing more is coming."""


def _wait(run: Run, timeout: float | None, start: int | None) -> int:
    """The exit code of the running step. `start` is where its output begins in the log, for a
    step that runs a script to its end: a script error can stop the script before its `quit`, and
    Godot then stays open. One that reports an error and then says nothing is not waited for."""
    if start is None or timeout is None:
        return run.process.wait(timeout)
    deadline = time.monotonic() + timeout
    size, since = start, time.monotonic()
    while True:
        with contextlib.suppress(subprocess.TimeoutExpired):
            return run.process.wait(max(0, min(1, deadline - time.monotonic())))
        now = time.monotonic()
        if now >= deadline:
            raise subprocess.TimeoutExpired(run.process.args, timeout)
        if (grown := run.log.stat().st_size) != size:
            size, since = grown, now
        elif now - since >= QUIET_AFTER_ERROR and _script_failed(run, start):
            raise _Hung


def _checks(run: Run, start: int, ended_well: bool) -> dict[str, str]:
    """What the tests said of each criterion. One "fail" outweighs any "ok", and an "ok" from a run
    that failed counts for nothing: a test may have passed on code that never loaded."""
    found: dict[str, str] = {}
    for key, said in _CHECK.findall(_printed(run, start)):
        if said == "fail" or (ended_well and key not in found):
            found[key] = said
    return found


def _export_home(data_dir: Path) -> Path:
    """A new home folder that holds only the way to the person's export templates."""
    home = data_dir / "studio" / "export-home"
    shutil.rmtree(home, ignore_errors=True)  # removes the link, not what it leads to
    templates = Path("Library/Application Support/Godot/export_templates")
    (home / templates).parent.mkdir(parents=True)
    (home / templates).symlink_to(Path.home() / templates)
    return home


def _sandbox(
    run: Run, steps: list[Step], data_dir: Path, engine: dict, shots: Path
) -> list[Step] | None:
    """The steps inside the pipeline's sandbox: no network, nothing of the person's to read, and
    writes only to the game's folder and what this run makes. None where it isn't done."""
    if sys.platform != "darwin" or os.environ.get("APOLLO_SANDBOX") == "0":
        return None
    if run.kind not in SANDBOXED.get(engine["id"], ()):
        return None
    godot = engine["id"] == "godot"
    read, write, home = [], [run.folder], run.saves
    if godot and run.kind == "export":
        platform = next(p["platform"] for p in presets(run.folder) if p["name"] == run.preset)
        if platform not in SANDBOXED_EXPORTS:
            return None
        home = _export_home(data_dir)
        read.append(Path.home() / "Library/Application Support/Godot/export_templates")
    if run.output:
        write.append(run.output.parent)
    if run.script:
        read.append(run.script)
    played = run.kind in ("game", "build")
    if godot and played:
        read += [CAPTURE, CAPTURE_NODE]
        write.append(run.request.parent)
        # A link in the game must not lead the game's writes out of it.
        if shots.resolve().is_relative_to(shots.parents[1].resolve()):
            shots.mkdir(parents=True, exist_ok=True)
            write.append(shots)
    if not godot:
        # Node often lives in the person's home, where nothing else may be read.
        node = Path(engine["program"]).resolve().parents[1]
        if not Path.home().resolve().is_relative_to(node):
            read.append(node)
    tmp = home / ".tmp"
    tmp.mkdir(exist_ok=True)
    write += [home, tmp]  # the last is what sandbox.py makes the temporary folder
    settings = pipeline_settings()
    wrap = [settings.python, "-I", str(settings.pipeline_dir / "tools" / "core" / "sandbox.py")]
    if godot and played:
        wrap.append("--window")
    # A copy's `.git` says where its repository is: Apollo runs git there, unsandboxed.
    wrap += ["--keep", r"/[.]git(/|$)"]
    for path in read:
        wrap += ["--read", str(path)]
    for path in write:
        wrap += ["--write", str(path)]
    run.home = home
    return [([*wrap, "--", *argv], timeout) for argv, timeout in steps]


def _verdict(run: Run, start: int, first: Path, code: int | None) -> int | None:
    """Whether a build that was played passed: it drew its picture, printed no error and didn't
    crash. None when it was stopped before it could show either way."""
    drew = first.is_file() and first.stat().st_size > 0
    errors = _ERROR.search(_NO_CERTIFICATES.sub("", _printed(run, start)))
    stopped = run.stopped.is_set()
    if stopped and not drew and not errors:
        return None
    wrong = []
    if not drew:
        wrong.append("it drew no picture")
    if errors:
        wrong.append("it printed errors")
    if not stopped and code:
        wrong.append(f"it ended with code {code}")
    said = f"ERROR: The build failed: {', '.join(wrong)}." if wrong else "The build passed."
    with run.log.open("a", encoding="utf-8") as out:
        out.write(f"\n{said}\n")
    return 1 if wrong else 0


def _drive(run: Run, steps: list[Step], own_saves: bool) -> None:
    env = {
        **processes.environment(*_ENV),
        "APOLLO_SHOT_REQUEST": str(run.request),
        "APOLLO_INPUT_REQUEST": str(run.inputs),
        **run.env,
    }
    first = run.request.with_name("first.png")
    if run.kind == "build":
        env["APOLLO_FIRST_SHOT"] = str(first)
    code: int | None = 1
    last = 0  # where the last step's output starts in the log
    try:
        # An export being played already says which code it holds.
        fixed = run.kind == "build"
        if not fixed:
            run.code = builds.code(run.folder) if run.folder else None
        with run.log.open("ab") as out:
            for index, (argv, timeout) in enumerate(steps):
                # Again just before the game itself: Godot's import can add files to the project.
                if not fixed and run.folder and index and index == len(steps) - 1:
                    run.code = builds.code(run.folder)
                # Only the game itself: what comes before it, like Godot's import, needs the
                # person's own settings.
                apart = _kept_apart(run.saves) if own_saves and index == len(steps) - 1 else {}
                if run.home:
                    # The person's home can't be read or written, for the import either.
                    apart = {"HOME": str(run.home), "TMPDIR": str(run.home / ".tmp")}
                script = index == len(steps) - 1 and run.kind in SCRIPTED
                if index == len(steps) - 1:
                    out.flush()
                    last = run.log.stat().st_size
                with _lock:
                    if run.stopped.is_set():
                        return
                    run.process = subprocess.Popen(
                        argv,
                        stdin=subprocess.DEVNULL,
                        stdout=out,
                        stderr=subprocess.STDOUT,
                        env=env | apart,
                        # A sandboxed program can't read the server's own folder.
                        cwd=run.folder if run.home else None,
                        start_new_session=True,
                    )
                try:
                    code = _wait(run, timeout, last if script else None)
                    # What comes next would run what was built before, and pass for this.
                    if code and run.strict:
                        break
                except subprocess.TimeoutExpired:
                    _kill(run.process)
                    run.process.wait()
                    out.write(f"\nERROR: Stopped after {timeout:.0f} s.\n".encode())
                    code = 1
                    break
                except _Hung:
                    _kill(run.process)
                    run.process.wait()
                    out.write(
                        f"\nERROR: Stopped: nothing for {QUIET_AFTER_ERROR:.0f} s after a script "
                        "error, which can keep a script from reaching `quit`.\n".encode()
                    )
                    code = 1
                    break
    except OSError as exc:
        log.warning("couldn't run the game", exc_info=True)
        with run.log.open("a", encoding="utf-8") as out:
            out.write(f"ERROR: Couldn't start Godot: {exc}\n")
    finally:
        if run.kind == "tests" and (found := _unity_failures(run)):
            with run.log.open("a", encoding="utf-8") as out:
                out.write(found)
        if code == 0 and run.kind in ("tests", "simulate") and _script_failed(run, last):
            with run.log.open("a", encoding="utf-8") as out:
                out.write("ERROR: Godot reported script errors, so this run failed.\n")
            code = 1
        if run.kind == "tests" and run.log.is_file():
            run.checks = _checks(run, last, code == 0)
            # A test can print a failed criterion and still end well. The "ok"s above stay.
            if code == 0 and "fail" in run.checks.values():
                with run.log.open("a", encoding="utf-8") as out:
                    out.write("ERROR: A criterion was reported as failed, so this run failed.\n")
                code = 1
        # Godot can end well without having written anything.
        if code == 0 and run.output and not _made(run.output) and not run.stopped.is_set():
            with run.log.open("a", encoding="utf-8") as out:
                out.write("ERROR: Godot made no file.\n")
            code = 1
        for left in run.temporary:
            shutil.rmtree(left) if left.is_dir() else left.unlink(missing_ok=True)
        run.exit_code = None if run.stopped.is_set() else code
        if run.kind == "build":
            run.exit_code = _verdict(run, last, first, code)
        if run.kind == "export" and run.exit_code == 0:
            _marker(run.output).write_text(json.dumps({"code": run.code}), "utf-8")
        _remember(run)
        run.done = True


def start(
    data_dir: Path,
    project: Project,
    kind: str,
    build_id: str | None,
    confirm: str | None,
    person: bool,
    preset: str = "",
    fresh: bool = False,
    seed: int | None = None,
    runs: int = 0,
    script: str = "",
) -> str | None:
    """Start the game, an exported build of it, its tests, a simulation, an editor script or an
    export. `fresh` forgets
    the saves of earlier runs; `seed` makes Godot's global random numbers repeat; `runs` is what
    a simulation is asked to play. For a branch that hasn't been run as it is now, returns the
    version a person has to confirm instead: it holds code an agent wrote."""
    found = _engine(project)
    folder = _target(data_dir, project, build_id)
    if found["id"] == "godot" and not found["program"]:
        raise PlayError("Godot isn't installed on the server (or set APOLLO_GODOT)")
    if found["id"] == "threejs" and not (found["program"] and found["npm"]):
        raise PlayError("Node.js isn't installed on the server")
    if found["id"] == "unreal" and not found["program"]:
        raise PlayError("Unreal Engine isn't installed on the server (or set APOLLO_UNREAL)")
    if found["id"] == "unity" and not found["program"]:
        raise PlayError("Unity isn't installed on the server (or set APOLLO_UNITY)")
    if kind == "install" and found["id"] != "threejs":
        raise PlayError("Only web games have packages to install")
    if kind == "tests" and not has_tests(folder):
        raise PlayError("The game has no tests")
    if kind == "simulate" and not has_simulation(folder):
        raise PlayError(f'The game has no simulation: {SIMULATION}, or a "simulate" npm script')
    if kind == "script":
        # What the script changes is the game's code: it goes on a branch a person reviews.
        if not build_id:
            raise PlayError("An editor script changes the game: run it on a task's branch")
        if found["id"] not in SCRIPTS:
            raise PlayError("This engine has no editor to script: change the game's files")
        if not 0 < len(script) <= MAX_SCRIPT:
            raise PlayError(f"Give a script of at most {MAX_SCRIPT} characters")
        if found["id"] == "unity" and (folder / "Assets" / "Editor" / "ApolloScript.cs").exists():
            raise PlayError("The game has its own Assets/Editor/ApolloScript.cs")
    if kind == "build" and found["id"] not in ("godot", "threejs"):
        raise PlayError("Apollo plays the builds of Godot and web games only")
    if kind != "install" and needs_install(folder):
        raise PlayError("Install the game's packages first")
    output = None
    if kind == "export":
        output = _output(data_dir, project, folder, preset, build_id)
    exported = None
    if kind == "build":
        exported = _exported(data_dir, project, folder, preset, build_id)
    if build_id:
        version = builds.changes(data_dir, project, build_id)["version"]
        if builds.get(data_dir, project, build_id).get("run_version") != version:
            if confirm != version or not person:
                return version
            builds.ran(data_dir, project, build_id, version)
    work = data_dir / "studio" / "play"
    # What a sandboxed game may write, apart from the log and the results.
    io = work / "io"
    io.mkdir(parents=True, exist_ok=True)
    with _lock:
        current = _runs.get(data_dir)
        if current and not current.done:
            raise PlayError("Stop what is running first")
        run = Run(
            kind, project.name, build_id, work / "log.txt", io / "shot-request", io / "input"
        )
        run.preset, run.output = preset, output
        run.folder = folder
        if kind == "script":
            run.script = work / f"script.{SCRIPTS[found['id']]}"
            if found["id"] == "unity":
                # Unity only compiles what is in the project: put there, and taken away after.
                editor = folder / "Assets" / "Editor"
                run.script = editor / "ApolloScript.cs"
                made = [run.script, run.script.with_name("ApolloScript.cs.meta")]
                if not editor.exists():
                    made += [editor, editor.with_name("Editor.meta")]
                run.temporary = made
                editor.mkdir(parents=True, exist_ok=True)
            run.script.write_text(script, "utf-8")
        run.saves = data_dir / "studio" / "saves" / project.name
        if fresh:
            shutil.rmtree(run.saves, ignore_errors=True)
        run.saves.mkdir(parents=True, exist_ok=True)
        if exported:
            export, run.code = exported
            if found["id"] == "godot":
                try:
                    run.built = _copy_build(export, work / "built")
                except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
                    raise PlayError(f"Couldn't copy the build: {exc}") from None
                run.folder = work / "built"
            else:
                run.built = export.parent
        if seed is not None:
            run.env["APOLLO_SEED"] = str(seed)
        if fresh:
            run.env["APOLLO_FRESH"] = "1"
        if runs:
            run.env["APOLLO_SIM_RUNS"] = str(runs)
        run.strict = found["id"] in ("unreal", "unity") or kind == "script"
        if output:
            # An older export must not pass for this one.
            shutil.rmtree(output.parent, ignore_errors=True)
            _marker(output).unlink(missing_ok=True)
            output.parent.mkdir(parents=True)
        run.log.write_bytes(b"")
        _unity_results(run).unlink(missing_ok=True)
        run.request.unlink(missing_ok=True)
        run.inputs.unlink(missing_ok=True)
        run.request.with_name("first.png").unlink(missing_ok=True)
        _runs[data_dir] = run
    own_saves = found["id"] == "godot" and kind != "export"
    steps = _steps(run, found, folder, data_dir)
    sandboxed = _sandbox(run, steps, data_dir, found, _shots(project))
    if sandboxed:
        note = "Apollo runs this sandboxed: no network, writes only to the game and this run.\n"
        run.log.write_text(note, "utf-8")
    thread = threading.Thread(target=_drive, args=(run, sandboxed or steps, own_saves))
    thread.daemon = True
    thread.start()
    return None


def _unattended_file(data_dir: Path) -> Path:
    # In Apollo's data, never in the game: an agent that writes the game must not set this.
    return data_dir / "studio" / "unattended.json"


def unattended(data_dir: Path, project: str) -> bool:
    """Whether the person lets agents run this game without being asked each time."""
    try:
        found = json.loads(_unattended_file(data_dir).read_text("utf-8"))
    except (OSError, ValueError):
        return False
    return isinstance(found, list) and project in found


def set_unattended(data_dir: Path, project: str, on: bool) -> None:
    path = _unattended_file(data_dir)
    with _lock:
        try:
            found = set(json.loads(path.read_text("utf-8")))
        except (OSError, ValueError, TypeError):
            found = set()
        found = found | {project} if on else found - {project}
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(sorted(found)), "utf-8")


def stop(data_dir: Path) -> None:
    with _lock:
        run = _runs.get(data_dir)
        if not run or run.done:
            return
        run.stopped.set()
        if run.process:
            _kill(run.process)


def status(data_dir: Path, project: Project) -> dict:
    run = _runs.get(data_dir)
    tests = bool(project.folder and has_tests(project.folder))
    if not run or run.project != project.name:
        busy = bool(run and not run.done)
        return {
            "run": None,
            "log": "",
            "errors": 0,
            "busy": busy,
            "has_tests": tests,
            "has_simulation": bool(project.folder and has_simulation(project.folder)),
            "unattended": unattended(data_dir, project.name),
            "presets": presets(project.folder) if project.folder else [],
            "needs_install": bool(project.folder and needs_install(project.folder)),
        }
    try:
        with run.log.open("rb") as f:
            # More than is shown: what is taken out below would otherwise leave little.
            f.seek(max(0, run.log.stat().st_size - TAIL_BYTES * 10))
            # Godot colours its import progress even into a file.
            text = _PROGRESS.sub("", _COLOUR.sub("", f.read().decode(errors="replace")))
            text = _REFUSED.sub("", text)
            text = _NO_CERTIFICATES.sub("", text)
            text = _BLANKS.sub("\n\n", text)[-TAIL_BYTES:]
    except OSError:
        text = ""
    folder = project.folder
    # A merged or discarded branch has no copy left: then the game is what there is.
    if run.build:
        copy = Path(builds.get(data_dir, project, run.build)["worktree"])
        if copy.is_dir():
            folder, tests = copy, has_tests(copy)
    made = run.done and run.exit_code == 0 and run.output
    return {
        "run": {
            "kind": run.kind,
            "build": run.build,
            "running": not run.done,
            "exit_code": run.exit_code,
            "output": str(made) if made else None,
            "code": run.code,
        },
        "log": text,
        "errors": len(_ERROR.findall(text)),
        "busy": not run.done,
        "has_tests": tests,
        "has_simulation": bool(folder and has_simulation(folder)),
        "unattended": unattended(data_dir, project.name),
        "presets": presets(folder) if folder else [],
        "needs_install": bool(folder and needs_install(folder)),
    }


def _game(data_dir: Path, project: Project) -> Run:
    run = _runs.get(data_dir)
    if not run or run.done or run.kind not in ("game", "build") or run.project != project.name:
        raise PlayError("Run the game first")
    return run


def _number(event: dict, key: str, low: float, high: float, default: float | None = None) -> float:
    value = event.get(key, default)
    if isinstance(value, bool) or not isinstance(value, int | float) or not low <= value <= high:
        raise PlayError(f"An event's {key} is a number from {low} to {high}")
    return float(value)


def _event(event: dict) -> dict:
    """One input event as the capture script takes it."""
    kind = event.get("type")
    if kind in ("click", "move"):
        out = {"type": kind, "x": _number(event, "x", 0, 1), "y": _number(event, "y", 0, 1)}
        return out | {"button": "right" if event.get("button") == "right" else "left"}
    if kind in ("key", "action"):
        name = event.get(kind)
        if not isinstance(name, str) or not name:
            raise PlayError(f'A "{kind}" event names its {kind}')
        return {"type": kind, kind: name[:64], "seconds": _number(event, "seconds", 0, 10, 0.1)}
    if kind == "wait":
        return {"type": kind, "seconds": _number(event, "seconds", 0, 30)}
    if kind == "speed":
        return {"type": kind, "scale": _number(event, "scale", 0, MAX_SPEED)}
    raise PlayError("An event's type is click, move, key, action, wait or speed")


def send_input(data_dir: Path, project: Project, events: list[dict]) -> None:
    """Hand the running game some input, and wait until it has taken it."""
    run = _game(data_dir, project)
    if not 0 < len(events) <= MAX_EVENTS:
        raise PlayError(f"Send 1 to {MAX_EVENTS} events")
    checked = [_event(e) for e in events]
    seconds = sum(e.get("seconds", 0) for e in checked)
    if seconds > MAX_PLAY_SECONDS:
        raise PlayError(f"Send at most {MAX_PLAY_SECONDS} s of input at a time")
    if run.inputs.exists():
        raise PlayError("The game is still taking the last input")
    # Renamed into place, so the game never reads half a file.
    tmp = run.inputs.with_name("input.tmp")
    tmp.write_text(json.dumps(checked), "utf-8")
    tmp.replace(run.inputs)
    deadline = time.monotonic() + seconds + SHOT_TIMEOUT
    while time.monotonic() < deadline and not run.done:
        if not run.inputs.exists():
            return
        time.sleep(0.1)
    run.inputs.unlink(missing_ok=True)
    raise PlayError("The game didn't take the input: is it still starting, or has it closed?")


def _shots(project: Project) -> Path:
    if not project.folder:
        raise PlayError("Open a folder first")
    return project.folder / HOME / "shots"


def screenshot(data_dir: Path, project: Project) -> dict:
    run = _game(data_dir, project)
    folder = _shots(project)
    folder.mkdir(parents=True, exist_ok=True)
    # Godot would otherwise import every picture into the game.
    (folder / ".gdignore").touch()
    ignore = folder.parent / ".gitignore"
    # The rest of apollo/ is the game's design and tasks, to commit; its pictures are not.
    if not ignore.exists() and not ignore.is_symlink():
        ignore.write_text("shots/\n", "utf-8")
    name = f"{datetime.now(UTC):%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:4]}.png"
    target = folder / name
    run.request.write_text(str(target), "utf-8")
    deadline = time.monotonic() + SHOT_TIMEOUT
    size = -1
    # Done once the file has stopped growing.
    while time.monotonic() < deadline and not run.done:
        now = target.stat().st_size if target.is_file() else -1
        if now > 0 and now == size:
            return {"name": name, "build": run.build, "heard": _heard(target)}
        size = now
        time.sleep(0.2)
    run.request.unlink(missing_ok=True)
    raise PlayError("The game didn't give a picture: is it still starting?")


def _heard(picture: Path) -> dict | None:
    beside = picture.with_name(f"{picture.name}.json")
    try:
        found = json.loads(beside.read_text("utf-8"))
    except (OSError, ValueError):
        return None
    beside.unlink(missing_ok=True)
    return found if isinstance(found, dict) else None


def shot(project: Project, name: str) -> Path | None:
    if not SHOT_NAME.fullmatch(name):
        return None
    return _shots(project) / name
