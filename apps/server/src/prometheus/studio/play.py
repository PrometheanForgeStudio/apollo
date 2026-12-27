"""Run the game, or a task's branch of it: its log, a picture of it, and its tests. Godot only.

One run at a time, held by this server process. The log is in `<data dir>/studio/play/`,
pictures in the project's `apollo/shots/`.
"""

import contextlib
import logging
import os
import re
import signal
import subprocess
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
TESTS = "tests/run_tests.gd"
IMPORT_TIMEOUT = 600
TEST_TIMEOUT = 600
SHOT_TIMEOUT = 15
TAIL_BYTES = 40_000
SHOT_NAME = re.compile(r"\d{8}-\d{6}-[0-9a-f]{4}\.png")
_ERROR = re.compile(r"^(?:SCRIPT |USER SCRIPT |USER )?(?:ERROR|Parse Error)\b", re.MULTILINE)
_COLOUR = re.compile(r"\x1b\[[0-9;]*m")
_ENV = ("TMPDIR", "TEMP", "DISPLAY", "WAYLAND_DISPLAY", "XDG_RUNTIME_DIR", "XDG_CONFIG_HOME")
_ENV += ("XDG_DATA_HOME", "SystemRoot", "APPDATA", "LOCALAPPDATA", "USERPROFILE")


class PlayError(ValueError):
    pass


@dataclass
class Run:
    kind: str
    """game or tests."""
    project: str
    build: str | None
    log: Path
    request: Path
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
    if (found.get("engine") or {}).get("id") != "godot":
        raise PlayError("Apollo can only run Godot games so far")
    return found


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


def _steps(run: Run, program: str, folder: Path) -> list[tuple[list[str], float | None]]:
    """What to run, in order, each with the longest it may take."""
    base = [program, "--path", str(folder)]
    # A new copy of a game has nothing imported yet, and an agent may have added assets.
    prepare = ([*base, "--headless", "--import"], IMPORT_TIMEOUT)
    if run.kind == "tests":
        return [prepare, ([*base, "--headless", "--script", f"res://{TESTS}"], TEST_TIMEOUT)]
    return [prepare, ([*base, "--script", str(CAPTURE)], None)]


def _drive(run: Run, steps: list[tuple[list[str], float | None]]) -> None:
    env = {**processes.environment(*_ENV), "APOLLO_SHOT_REQUEST": str(run.request)}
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
        run.exit_code = None if run.stopped.is_set() else code
        run.done = True


def start(
    data_dir: Path,
    project: Project,
    kind: str,
    build_id: str | None,
    confirm: str | None,
    person: bool,
) -> str | None:
    """Start the game or its tests. For a branch that hasn't been run as it is now, returns the
    version a person has to confirm instead: it holds code an agent wrote."""
    found = _engine(project)
    folder = _target(data_dir, project, build_id)
    if not found.get("program"):
        raise PlayError("Godot isn't installed on the server (or set APOLLO_GODOT)")
    if kind == "tests" and not (folder / TESTS).is_file():
        raise PlayError(f"The game has no {TESTS}")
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
        run = Run(kind, project.name, build_id, work / "log.txt", work / "shot-request")
        run.log.write_bytes(b"")
        run.request.unlink(missing_ok=True)
        _runs[data_dir] = run
    thread = threading.Thread(target=_drive, args=(run, _steps(run, found["program"], folder)))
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
    tests = bool(project.folder and (project.folder / TESTS).is_file())
    if not run or run.project != project.name:
        busy = bool(run and not run.done)
        return {"run": None, "log": "", "errors": 0, "busy": busy, "has_tests": tests}
    try:
        with run.log.open("rb") as f:
            f.seek(max(0, run.log.stat().st_size - TAIL_BYTES))
            # Godot colours its import progress even into a file.
            text = _COLOUR.sub("", f.read().decode(errors="replace"))
    except OSError:
        text = ""
    if run.build:
        build = builds.get(data_dir, project, run.build)
        tests = (Path(build["worktree"]) / TESTS).is_file()
    return {
        "run": {
            "kind": run.kind,
            "build": run.build,
            "running": not run.done,
            "exit_code": run.exit_code,
        },
        "log": text,
        "errors": len(_ERROR.findall(text)),
        "busy": not run.done,
        "has_tests": tests,
    }


def _shots(project: Project) -> Path:
    if not project.folder:
        raise PlayError("Open a folder first")
    return project.folder / HOME / "shots"


def screenshot(data_dir: Path, project: Project) -> dict:
    run = _runs.get(data_dir)
    if not run or run.done or run.kind != "game" or run.project != project.name:
        raise PlayError("Run the game first")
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
