"""Run a child process with a log, an optional time limit, and clean-up of everything it started.

Windows, Linux and macOS. The child gets its own process group (POSIX session / Windows
CREATE_NEW_PROCESS_GROUP) so a cancel or timeout ends its children too, not only the child.
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Callable, Sequence

IS_WINDOWS = sys.platform.startswith("win")


class ProcessFailed(RuntimeError):
    def __init__(self, message: str, returncode: int | None, tail: str = ""):
        super().__init__(message)
        self.returncode = returncode
        self.tail = tail


class Cancelled(RuntimeError):
    pass


def kill_tree(proc: subprocess.Popen) -> None:
    if proc.poll() is not None:
        return
    try:
        if IS_WINDOWS:
            subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True)
        else:
            os.killpg(proc.pid, signal.SIGTERM)
            try:
                proc.wait(5)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError, OSError):
        try:
            proc.kill()
        except OSError:
            pass


def run(cmd: Sequence[str | os.PathLike], log: Path, *, cwd: Path | None = None, env: dict | None = None,
        timeout_s: float | None = None, cancelled: Callable[[], bool] = lambda: False) -> str:
    """Run cmd, appending its output to `log`. Returns the last ~4 KB of output; raises on failure."""
    log.parent.mkdir(parents=True, exist_ok=True)
    kwargs: dict = {}
    if IS_WINDOWS:
        kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP  # type: ignore[attr-defined]
    else:
        kwargs["start_new_session"] = True
    with open(log, "ab") as out:
        out.write(("$ " + " ".join(str(c) for c in cmd) + "\n").encode())
        out.flush()
        proc = subprocess.Popen([str(c) for c in cmd], cwd=cwd, env=env, stdout=out, stderr=subprocess.STDOUT,
                                stdin=subprocess.DEVNULL, **kwargs)
        start = time.monotonic()
        try:
            while proc.poll() is None:
                if cancelled():
                    kill_tree(proc)
                    raise Cancelled("cancelled")
                if timeout_s is not None and time.monotonic() - start > timeout_s:
                    kill_tree(proc)
                    raise ProcessFailed(f"{Path(str(cmd[0])).name} took longer than {timeout_s:g}s and was stopped",
                                        None, _tail(log))
                time.sleep(0.2)
        except BaseException:
            kill_tree(proc)
            raise
    tail = _tail(log)
    if proc.returncode != 0:
        raise ProcessFailed(f"{Path(str(cmd[0])).name} exited with {proc.returncode}", proc.returncode, tail)
    return tail


def _tail(log: Path, size: int = 4096) -> str:
    try:
        with open(log, "rb") as f:
            f.seek(0, 2)
            n = f.tell()
            f.seek(max(0, n - size))
            return f.read().decode(errors="replace")
    except OSError:
        return ""


class CancelFlag:
    """Set by SIGTERM/SIGINT (POSIX) or SIGBREAK/SIGINT (Windows), so a pipeline stops between steps."""

    def __init__(self) -> None:
        self._event = threading.Event()

    def install(self) -> "CancelFlag":
        def handler(signum, frame):  # noqa: ARG001
            self._event.set()
        for name in ("SIGTERM", "SIGINT", "SIGBREAK"):
            sig = getattr(signal, name, None)
            if sig is not None:
                try:
                    signal.signal(sig, handler)
                except (ValueError, OSError):
                    pass
        return self

    def __call__(self) -> bool:
        return self._event.is_set()

    def set(self) -> None:
        self._event.set()
