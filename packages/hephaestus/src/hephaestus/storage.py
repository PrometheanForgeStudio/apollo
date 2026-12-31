"""Small, safe file helpers: atomic JSON writes, exclusive locks, checksums, ids."""

from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def write_json(path: Path, data) -> None:
    """Write to a temp file in the same folder, then rename: readers never see half a file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".tmp-", suffix=".json", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
            f.write("\n")
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def read_json(path: Path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def slug(text: str, limit: int = 40) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return (s[:limit].strip("-")) or "asset"


def new_id(name: str) -> str:
    return f"{slug(name)}-{secrets.token_hex(3)}"


class Locked(RuntimeError):
    pass


class FileLock:
    """One owner at a time: an operating-system lock on the file, which also holds the owner's pid.

    The system drops the lock when the owner dies, however it dies, so a leftover file never
    blocks anyone, even when its pid has since been given to another process.
    """

    def __init__(self, path: Path):
        self.path = path
        self._fd: int | None = None

    def __enter__(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        for _ in range(5):  # someone may be probing it, or removing it as they leave
            fd = os.open(self.path, os.O_CREAT | os.O_RDWR)
            if _os_lock(fd):
                if _same_file(fd, self.path):
                    os.ftruncate(fd, 0)
                    os.write(fd, f"{os.getpid()} {time.time()}".encode())
                    self._fd = fd
                    return self
            os.close(fd)
            time.sleep(0.05)
        raise Locked(f"{self.path.parent.name} is being worked on by process {self._owner()}")

    def _owner(self) -> int | None:
        try:
            return int(self.path.read_text().split()[0])
        except (OSError, ValueError, IndexError):
            return None

    def __exit__(self, *exc):
        fd, self._fd = self._fd, None
        if os.name == "nt":  # an open file can't be removed there
            os.ftruncate(fd, 0)
            os.close(fd)
        try:
            self.path.unlink()
        except OSError:
            pass
        if os.name != "nt":  # removed while still held, so nobody locks a file about to go
            os.close(fd)


def lock_held(path: Path) -> bool:
    """Whether a live process holds the FileLock at ``path``."""
    try:
        fd = os.open(path, os.O_RDWR)
    except FileNotFoundError:
        return False
    try:
        return not _os_lock(fd)  # closing gives back what the probe took
    finally:
        os.close(fd)


def _os_lock(fd: int) -> bool:
    """Lock an open file without waiting; False when another owner has it."""
    if os.name == "nt":
        import msvcrt
        os.lseek(fd, 1 << 30, os.SEEK_SET)  # far past the text, which others must still read
        try:
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
        except OSError:
            return False
        finally:
            os.lseek(fd, 0, os.SEEK_SET)
        return True
    import fcntl
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return False
    return True


def _same_file(fd: int, path: Path) -> bool:
    try:
        return os.path.samestat(os.fstat(fd), os.stat(path))
    except FileNotFoundError:
        return False


def _pid_alive(pid: int | None) -> bool:
    if not pid:
        return False
    if os.name == "nt":
        import ctypes
        handle = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)  # type: ignore[attr-defined]
        if not handle:
            return False
        ctypes.windll.kernel32.CloseHandle(handle)  # type: ignore[attr-defined]
        return True
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True
