"""Running a run's steps to their end, and saying how it went. One thread for each run."""

import contextlib
import json
import logging
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

from prometheus import processes
from prometheus.studio import builds
from prometheus.studio.play.engines.base import SCRIPTED, Engine
from prometheus.studio.play.exports import made, marker
from prometheus.studio.play.logs import ERROR, NO_CERTIFICATES, checks, printed
from prometheus.studio.play.model import Run, Step, lock
from prometheus.studio.play.results import remember

log = logging.getLogger(__name__)

QUIET_AFTER_ERROR = 30
_ENV = ("TMPDIR", "TEMP", "DISPLAY", "XAUTHORITY", "WAYLAND_DISPLAY", "XDG_RUNTIME_DIR")


def kill(process: subprocess.Popen) -> None:
    """The program and whatever it started."""
    if process.poll() is not None:
        return
    if hasattr(os, "killpg"):
        with contextlib.suppress(ProcessLookupError, PermissionError):
            os.killpg(process.pid, signal.SIGKILL)
    else:
        process.kill()


def kept_apart(saves: Path) -> dict[str, str]:
    """What makes Godot keep the game's save files under `saves`: each system looks elsewhere.
    On Linux `HOME` stays: the window system finds its login file there."""
    name = {"darwin": "HOME", "win32": "APPDATA"}.get(sys.platform, "XDG_DATA_HOME")
    return {name: str(saves)}


class _Hung(Exception):
    """A Godot script failed and nothing more is coming."""


def _wait(run: Run, engine: Engine, timeout: float | None, start: int | None) -> int:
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
        elif now - since >= QUIET_AFTER_ERROR and engine.script_failed(run, start):
            raise _Hung


def _verdict(run: Run, start: int, first: Path, code: int | None) -> int | None:
    """Whether a build that was played passed: it drew its picture, printed no error and didn't
    crash. None when it was stopped before it could show either way."""
    drew = first.is_file() and first.stat().st_size > 0
    errors = ERROR.search(NO_CERTIFICATES.sub("", printed(run, start)))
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


def drive(run: Run, engine: Engine, steps: list[Step], own_saves: bool) -> None:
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
                apart = kept_apart(run.saves) if own_saves and index == len(steps) - 1 else {}
                if run.home:
                    # The person's home can't be read or written, for the import either.
                    apart = {"HOME": str(run.home), "TMPDIR": str(run.home / ".tmp")}
                script = index == len(steps) - 1 and run.kind in SCRIPTED
                if index == len(steps) - 1:
                    out.flush()
                    last = run.log.stat().st_size
                with lock:
                    if run.stopped.is_set():
                        return
                    run.process = subprocess.Popen(
                        argv,
                        stdin=subprocess.DEVNULL,
                        stdout=out,
                        stderr=subprocess.STDOUT,
                        env=env | apart,
                        # A sandboxed program can't read the server's own folder.
                        cwd=run.folder if run.home or engine.in_game_folder else None,
                        start_new_session=True,
                    )
                try:
                    code = _wait(run, engine, timeout, last if script else None)
                    # What comes next would run what was built before, and pass for this.
                    if code and run.strict:
                        break
                except subprocess.TimeoutExpired:
                    kill(run.process)
                    run.process.wait()
                    out.write(f"\nERROR: Stopped after {timeout:.0f} s.\n".encode())
                    code = 1
                    break
                except _Hung:
                    kill(run.process)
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
            out.write(f"ERROR: Couldn't start the game: {exc}\n")
    finally:
        if run.kind == "tests" and (found := engine.test_failures(run)):
            with run.log.open("a", encoding="utf-8") as out:
                out.write(found)
        if code == 0 and run.kind in ("tests", "simulate") and engine.script_failed(run, last):
            with run.log.open("a", encoding="utf-8") as out:
                out.write("ERROR: Godot reported script errors, so this run failed.\n")
            code = 1
        if run.kind == "tests" and run.log.is_file():
            run.checks = checks(run, last, code == 0)
            # A test can print a failed criterion and still end well. The "ok"s above stay.
            if code == 0 and "fail" in run.checks.values():
                with run.log.open("a", encoding="utf-8") as out:
                    out.write("ERROR: A criterion was reported as failed, so this run failed.\n")
                code = 1
        # An engine can end well without having written anything.
        if code == 0 and run.output and not made(run.output) and not run.stopped.is_set():
            with run.log.open("a", encoding="utf-8") as out:
                out.write("ERROR: The engine made no file.\n")
            code = 1
        for left in run.temporary:
            shutil.rmtree(left) if left.is_dir() else left.unlink(missing_ok=True)
        run.exit_code = None if run.stopped.is_set() else code
        if run.kind == "build":
            run.exit_code = _verdict(run, last, first, code)
        if run.kind == "export" and run.exit_code == 0:
            marker(run.output).write_text(json.dumps({"code": run.code}), "utf-8")
        remember(run)
        run.done = True
