"""Run the game, or a task's branch of it: its log, a picture of it, its tests and its export.

Godot games, three.js games built with Vite, and Unreal games.
Unity gets tests and builds, which have never run against a real Unity.

One run at a time, held by this server process. The log is in `<data dir>/studio/play/`,
pictures in the project's `apollo/shots/`,
exported builds in `<data dir>/studio/exports/`.
"""

import contextlib
import hashlib
import json
import logging
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from prometheus import processes
from prometheus.studio import builds
from prometheus.studio.pipeline import run_json
from prometheus.studio.projects import HOME, Project

log = logging.getLogger(__name__)

CAPTURE = Path(__file__).with_name("godot_capture.gd")
WEB_CAPTURE = Path(__file__).with_name("web_capture.mjs")
UNREAL_CAPTURE = Path(__file__).with_name("unreal_capture")
TESTS = "tests/run_tests.gd"
PRESETS = "export_presets.cfg"
IMPORT_TIMEOUT = 600
EXPORT_TIMEOUT = 3600
TEST_TIMEOUT = 600
SHOT_TIMEOUT = 15
MAX_EVENTS = 50
MAX_PLAY_SECONDS = 60
TAIL_BYTES = 40_000
SHOT_NAME = re.compile(r"\d{8}-\d{6}-[0-9a-f]{4}\.png")
_ERROR = re.compile(r"^(?:SCRIPT |USER SCRIPT |USER )?(?:ERROR|Parse Error)\b", re.MULTILINE)
_PRESET_VALUE = re.compile(r'(name|platform|export_path)="(.*)"')
_COLOUR = re.compile(r"\x1b\[[0-9;]*m")
_ENV = ("TMPDIR", "TEMP", "DISPLAY", "WAYLAND_DISPLAY", "XDG_RUNTIME_DIR", "XDG_CONFIG_HOME")
_ENV += ("XDG_DATA_HOME", "SystemRoot", "APPDATA", "LOCALAPPDATA", "USERPROFILE", "APOLLO_HEADLESS")


Step = tuple[list[str], float | None]
"""A program to run, and the longest it may take."""


class PlayError(ValueError):
    pass


@dataclass
class Run:
    kind: str
    """game, tests, export or install."""
    project: str
    build: str | None
    log: Path
    request: Path
    """Where a picture is asked for."""
    inputs: Path
    """Where input for the game is left."""
    preset: str = ""
    strict: bool = False
    """Whether a step that fails ends the run. Godot's import may fail and the game still run."""
    output: Path | None = None
    """The file an export makes."""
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


def runnable(folder: Path) -> bool:
    """Whether Apollo can start the game itself. Unity only plays inside its own editor."""
    return not _is_unity(folder)


def has_tests(folder: Path) -> bool:
    if _is_unity(folder):
        return (folder / "Assets" / "Tests").is_dir()
    if _uproject(folder):
        return (folder / "Source").is_dir()
    if _is_web(folder):
        return bool((_package(folder).get("scripts") or {}).get("test"))
    return (folder / TESTS).is_file()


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


def _unity_file(profile: str) -> str:
    """What a Unity build profile's output is called: some platforms insist on an extension."""
    name = profile.lower()
    return "game.exe" if "windows" in name else "game.app" if "mac" in name else "game"


def presets(folder: Path) -> list[dict]:
    """The export presets the game already has. Apollo keeps no list of platforms of its own.
    A web game has one: its build script. An Unreal game is packaged for this machine."""
    if _is_unity(folder):
        profiles = sorted((folder / "Assets" / "Settings" / "Build Profiles").glob("*.asset"))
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


def _web_steps(run: Run, engine: dict, folder: Path) -> list[Step]:
    npm = [engine["npm"], "--prefix", str(folder)]
    if run.kind == "install":
        return [([*npm, "install", "--no-fund", "--no-audit"], IMPORT_TIMEOUT)]
    if run.kind == "tests":
        return [([*npm, "test"], TEST_TIMEOUT)]
    if run.kind == "export":
        out = f"--outDir={run.output.parent}"
        return [([*npm, "run", "build", "--", out, "--emptyOutDir"], EXPORT_TIMEOUT)]
    return [([engine["program"], str(WEB_CAPTURE), str(folder)], None)]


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
    steps: list[Step] = []
    if (folder / "Source").is_dir():
        # C++ is compiled before the editor can load it.
        build = script("Build") if script else str(tools / HOST / "Build.sh")
        compile_ = [build, f"{project.stem}Editor", HOST, "Development", f"-project={project}"]
        steps.append((compile_, EXPORT_TIMEOUT))
    commandlet = editor.with_name(editor.name.replace("UnrealEditor", "UnrealEditor-Cmd"))
    if run.kind == "tests":
        tests = [str(commandlet), str(project), "-ExecCmds=Automation RunTests Project.;Quit"]
        tests += ["-unattended", "-nullrhi", "-nosplash", "-stdout"]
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
    game += [f"-PLUGIN={capture / 'ApolloCapture.uplugin'}", "-EnablePlugins=ApolloCapture"]
    if os.environ.get("APOLLO_HEADLESS"):
        game.append("-RenderOffScreen")
    steps.append(([*game, "-log", "-stdout"], None))
    return steps


def _unity_steps(run: Run, engine: dict, folder: Path) -> list[Step]:
    base = [engine["program"], "-batchmode", "-projectPath", str(folder), "-logFile", "-"]
    if run.kind == "tests":
        # Never with -quit: the editor would leave before the tests end.
        results = str(run.log.with_name("unity-tests.xml"))
        tests = [*base, "-runTests", "-testPlatform", "EditMode", "-testResults", results]
        return [(tests, TEST_TIMEOUT)]
    profile = f"Assets/Settings/Build Profiles/{run.preset}.asset"
    build = [*base, "-quit", "-activeBuildProfile", profile, "-build", str(run.output)]
    return [(build, EXPORT_TIMEOUT)]


def _steps(run: Run, engine: dict, folder: Path, data_dir: Path) -> list[Step]:
    """What to run, in order, each with the longest it may take."""
    if engine["id"] == "threejs":
        return _web_steps(run, engine, folder)
    if engine["id"] == "unreal":
        return _unreal_steps(run, engine, folder, data_dir)
    if engine["id"] == "unity":
        return _unity_steps(run, engine, folder)
    program = engine["program"]
    base = [program, "--path", str(folder)]
    # A new copy of a game has nothing imported yet, and an agent may have added assets.
    prepare = ([*base, "--headless", "--import"], IMPORT_TIMEOUT)
    if run.kind == "tests":
        return [prepare, ([*base, "--headless", "--script", f"res://{TESTS}"], TEST_TIMEOUT)]
    if run.kind == "export":
        export = [*base, "--headless", "--export-release", run.preset, str(run.output)]
        return [prepare, (export, EXPORT_TIMEOUT)]
    return [prepare, ([*base, "--script", str(CAPTURE)], None)]


def _made(output: Path) -> bool:
    """Whether an export left something. Unreal names its files itself."""
    return output.exists() or any(output.parent.glob("*/*"))


def last_results(data_dir: Path, project: Project) -> dict:
    """The newest finished tests and export of the project, by kind."""
    try:
        found = json.loads((data_dir / "studio" / "play" / "results.json").read_text("utf-8"))
        return found.get(project.name, {})
    except (OSError, ValueError, AttributeError):
        return {}


def _remember(run: Run) -> None:
    """Keep how tests and exports ended. Called by the one thread that drives the run."""
    if run.kind not in ("tests", "export") or run.exit_code is None:
        return
    path = run.log.with_name("results.json")
    try:
        found = json.loads(path.read_text("utf-8"))
    except (OSError, ValueError):
        found = {}
    at = datetime.now(UTC).isoformat(timespec="seconds")
    result = {"exit_code": run.exit_code, "at": at, "build": run.build}
    found.setdefault(run.project, {})[run.kind] = result
    try:
        path.write_text(json.dumps(found), "utf-8")
    except OSError:
        log.warning("couldn't keep the result", exc_info=True)


def _drive(run: Run, steps: list[Step]) -> None:
    env = {
        **processes.environment(*_ENV),
        "APOLLO_SHOT_REQUEST": str(run.request),
        "APOLLO_INPUT_REQUEST": str(run.inputs),
    }
    code: int | None = 1
    try:
        with run.log.open("ab") as out:
            for argv, timeout in steps:
                with _lock:
                    if run.stopped.is_set():
                        return
                    run.process = subprocess.Popen(
                        argv,
                        stdin=subprocess.DEVNULL,
                        stdout=out,
                        stderr=subprocess.STDOUT,
                        env=env,
                        start_new_session=True,
                    )
                try:
                    code = run.process.wait(timeout)
                    # What comes next would run what was built before, and pass for this.
                    if code and run.strict:
                        break
                except subprocess.TimeoutExpired:
                    _kill(run.process)
                    run.process.wait()
                    out.write(f"\nERROR: Stopped after {timeout:.0f} s.\n".encode())
                    code = 1
                    break
    except OSError as exc:
        log.warning("couldn't run the game", exc_info=True)
        with run.log.open("a", encoding="utf-8") as out:
            out.write(f"ERROR: Couldn't start Godot: {exc}\n")
    finally:
        # Godot can end well without having written anything.
        if code == 0 and run.output and not _made(run.output) and not run.stopped.is_set():
            with run.log.open("a", encoding="utf-8") as out:
                out.write("ERROR: Godot made no file.\n")
            code = 1
        run.exit_code = None if run.stopped.is_set() else code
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
) -> str | None:
    """Start the game, its tests or an export. For a branch that hasn't been run as it is now,
    returns the version a person has to confirm instead: it holds code an agent wrote."""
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
    if kind == "game" and not runnable(folder):
        raise PlayError("Apollo can't run a Unity game yet: press Play in the Unity editor")
    if kind == "install" and found["id"] != "threejs":
        raise PlayError("Only web games have packages to install")
    if kind == "tests" and not has_tests(folder):
        raise PlayError("The game has no tests")
    if kind != "install" and needs_install(folder):
        raise PlayError("Install the game's packages first")
    output = None
    if kind == "export":
        output = _output(data_dir, project, folder, preset, build_id)
    if build_id:
        version = builds.changes(data_dir, project, build_id)["version"]
        if builds.get(data_dir, project, build_id).get("run_version") != version:
            if confirm != version or not person:
                return version
            builds.ran(data_dir, project, build_id, version)
    work = data_dir / "studio" / "play"
    work.mkdir(parents=True, exist_ok=True)
    with _lock:
        current = _runs.get(data_dir)
        if current and not current.done:
            raise PlayError("Stop what is running first")
        run = Run(
            kind, project.name, build_id, work / "log.txt", work / "shot-request", work / "input"
        )
        run.preset, run.output = preset, output
        run.strict = found["id"] == "unreal"
        if output:
            # An older export must not pass for this one.
            shutil.rmtree(output.parent, ignore_errors=True)
            output.parent.mkdir(parents=True)
        run.log.write_bytes(b"")
        run.request.unlink(missing_ok=True)
        run.inputs.unlink(missing_ok=True)
        _runs[data_dir] = run
    thread = threading.Thread(target=_drive, args=(run, _steps(run, found, folder, data_dir)))
    thread.daemon = True
    thread.start()
    return None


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
            "presets": presets(project.folder) if project.folder else [],
            "needs_install": bool(project.folder and needs_install(project.folder)),
            "runnable": bool(project.folder and runnable(project.folder)),
        }
    try:
        with run.log.open("rb") as f:
            f.seek(max(0, run.log.stat().st_size - TAIL_BYTES))
            # Godot colours its import progress even into a file.
            text = _COLOUR.sub("", f.read().decode(errors="replace"))
    except OSError:
        text = ""
    folder = project.folder
    if run.build:
        folder = Path(builds.get(data_dir, project, run.build)["worktree"])
        tests = has_tests(folder)
    made = run.done and run.exit_code == 0 and run.output
    return {
        "run": {
            "kind": run.kind,
            "build": run.build,
            "running": not run.done,
            "exit_code": run.exit_code,
            "output": str(made) if made else None,
        },
        "log": text,
        "errors": len(_ERROR.findall(text)),
        "busy": not run.done,
        "has_tests": tests,
        "presets": presets(folder) if folder else [],
        "needs_install": bool(folder and needs_install(folder)),
        "runnable": bool(folder and runnable(folder)),
    }


def _game(data_dir: Path, project: Project) -> Run:
    run = _runs.get(data_dir)
    if not run or run.done or run.kind != "game" or run.project != project.name:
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
    raise PlayError("An event's type is click, move, key, action or wait")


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
    name = f"{datetime.now(UTC):%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:4]}.png"
    target = folder / name
    run.request.write_text(str(target), "utf-8")
    deadline = time.monotonic() + SHOT_TIMEOUT
    size = -1
    # Done once the file has stopped growing.
    while time.monotonic() < deadline and not run.done:
        now = target.stat().st_size if target.is_file() else -1
        if now > 0 and now == size:
            return {"name": name, "build": run.build}
        size = now
        time.sleep(0.2)
    run.request.unlink(missing_ok=True)
    raise PlayError("The game didn't give a picture: is it still starting?")


def shot(project: Project, name: str) -> Path | None:
    if not SHOT_NAME.fullmatch(name):
        return None
    return _shots(project) / name
