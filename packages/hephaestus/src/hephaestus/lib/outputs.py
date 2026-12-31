"""Record the files a command makes, for the Studio's job pages.

When the Studio starts a job it sets STUDIO_JOB_DIR. Then every file this Python process
opens for writing, renames into place or copies is listed in $STUDIO_JOB_DIR/outputs.txt
as it happens, one repo-relative path per line. Programs started with subprocess (Blender,
Pixal3D, the Unreal editor) write files Python never sees, so the paths they are given are
watched too: when the command ends, files in those places written since it started are added.

Without STUDIO_JOB_DIR nothing is installed and nothing changes.
"""

from __future__ import annotations

import atexit
import os
import sys
import time
from pathlib import Path

from hephaestus.lib.paths import REPO_ROOT
from hephaestus.lib.config import get_config

WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_TRUNC
SKIP_PARTS = {"__pycache__", ".git", "node_modules", ".kiln-studio"}


def _source_assets_root() -> Path:
    return Path(get_config().resolve("source_assets"))


class Recorder:
    def __init__(self, job_dir: Path, start: float | None = None):
        self.file = job_dir / "outputs.txt"
        self.start = start if start is not None else time.time()
        self.seen: set[str] = set()
        self.hints: set[Path] = set()
        self.busy = False

    def _relative(self, path) -> str | None:
        try:
            p = Path(os.fsdecode(path))
        except TypeError:
            return None
        if not p.is_absolute():
            p = Path.cwd() / p
        p = p.resolve()
        # Paths under source-assets (outside repo): keep as source-assets/<rest>
        try:
            rel = p.relative_to(_source_assets_root())
            return "source-assets/" + rel.as_posix()
        except ValueError:
            pass
        # Paths under repo root: keep as repo-relative
        try:
            rel = p.relative_to(REPO_ROOT())
        except (ValueError, OSError):
            return None
        if SKIP_PARTS.intersection(rel.parts) or rel.parts[:1] == ("studio",):
            return None
        return rel.as_posix()

    def add(self, path) -> None:
        rel = self._relative(path)
        if not rel or rel in self.seen:
            return
        self.seen.add(rel)
        self.busy = True  # writing the record must not record itself
        try:
            with open(self.file, "a", encoding="utf-8") as out:
                out.write(rel + "\n")
        finally:
            self.busy = False

    def hint(self, arg) -> None:
        """A path given to a subprocess: it, or the folder it names, may receive files."""
        if not isinstance(arg, (str, bytes, os.PathLike)):
            return
        text = os.fsdecode(arg)
        if "=" in text and not text.startswith("/"):
            text = text.split("=", 1)[1]
        if not text or len(text) > 1024 or "\n" in text:
            return
        rel = self._relative(text)
        if rel and "/" in rel:
            if rel.startswith("source-assets/"):
                rest = rel[len("source-assets/"):]
                p = _source_assets_root() / rest
                if not p.exists():
                    p = REPO_ROOT() / rel  # test fallback: source-assets under patched repo
                self.hints.add(p)
            else:
                self.hints.add(REPO_ROOT() / rel)

    def hook(self, event: str, args) -> None:
        if self.busy:
            return
        try:
            if event == "open":
                path, mode, flags = args
                if path is None or isinstance(path, int):
                    return
                writes = (isinstance(mode, str) and any(c in mode for c in "wax+")) or (
                    isinstance(flags, int) and flags & WRITE_FLAGS)
                if writes:
                    self.add(path)
            elif event in ("os.rename", "os.replace", "shutil.copyfile", "shutil.copymode", "os.link", "os.symlink"):
                self.add(args[1])
            elif event == "subprocess.Popen":
                _executable, argv, cwd, _env = args
                for arg in argv if isinstance(argv, (list, tuple)) else [argv]:
                    self.hint(arg)
                    if cwd and isinstance(arg, str) and not os.path.isabs(arg):
                        self.hint(os.path.join(os.fsdecode(cwd), arg))
        except Exception:  # an audit hook must never break the command
            pass

    def finish(self) -> None:
        """Add files written since the start in the places handed to subprocesses."""
        places: set[Path] = set()
        for hint in self.hints:
            if hint.is_dir():
                places.add(hint)
            elif hint.suffix:  # a file, made or not: its folder holds its siblings (sheets, LODs, logs)
                places.add(hint.parent)
        for place in places:
            if place == REPO_ROOT() or not place.is_dir():
                continue
            for root, dirs, files in os.walk(place):
                dirs[:] = [d for d in dirs if d not in SKIP_PARTS and not d.startswith(".")]
                if Path(root).relative_to(place).parts.__len__() > 2:
                    dirs[:] = []
                for name in files:
                    full = Path(root) / name
                    try:
                        if full.stat().st_mtime >= self.start - 1:
                            self.add(full)
                    except OSError:
                        pass


def install() -> Recorder | None:
    job_dir = os.environ.get("STUDIO_JOB_DIR")
    if not job_dir or not Path(job_dir).is_dir():
        return None
    recorder = Recorder(Path(job_dir))
    sys.addaudithook(recorder.hook)
    atexit.register(recorder.finish)
    return recorder
