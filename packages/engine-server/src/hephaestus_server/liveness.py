"""Whether a detached run's processes are still there."""

import os
import time
from pathlib import Path

QUIET = 30
"""Seconds without a heartbeat before a job's pid is taken to belong to something else."""
_quiet: dict[str, tuple[float, float]] = {}
"""Per run: the old heartbeat seen, and when. Watched again, as a machine may just have woken."""


def _alive(pid: int | None) -> bool:
    if not pid:
        return False
    if os.name == "nt":  # os.kill(pid, 0) would send Ctrl+C on Windows
        import ctypes

        handle = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)
        if handle:
            ctypes.windll.kernel32.CloseHandle(handle)
        return bool(handle)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _group_alive(pid: int) -> bool:
    """Whether anything the wrapper started is still running (it leads their process group)."""
    if os.name == "nt":
        return False
    try:
        os.killpg(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def job_alive(run: dict, folder: Path) -> bool:
    pid = run.get("pid")
    if not pid:
        return False
    if not _alive(pid):
        return _group_alive(pid)  # the wrapper was killed, its work carries on
    try:
        beat = (folder / "alive").stat().st_mtime
    except OSError:
        return True  # a job from before heartbeats
    if time.time() - beat < QUIET:
        return True
    seen, since = _quiet.get(run["id"], (None, 0.0))
    if seen != beat:
        _quiet[run["id"]] = (beat, time.monotonic())
        return True
    return time.monotonic() - since < QUIET
