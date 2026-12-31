"""Running git on the game's repository."""

import os
import shutil
import subprocess
from pathlib import Path

from muse_studio.work import WorkError

TIMEOUT = 120


class BuildError(WorkError):
    pass


def run_git(
    cwd: Path, *args: str, stdin: bytes | None = None, ok: bool = True, index: Path | None = None
) -> bytes:
    """Run git. Hooks are off: an agent can write one, and committing would then run it."""
    program = shutil.which("git")
    if not program:
        raise BuildError("Git isn't installed on the server")
    argv = [program, "-c", f"core.hooksPath={os.devnull}", "-c", "core.quotepath=false", *args]
    # A GIT_DIR from whoever started the server would point every command somewhere else.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    if index:
        env["GIT_INDEX_FILE"] = str(index)
    try:
        done = subprocess.run(
            argv, cwd=cwd, input=stdin, capture_output=True, timeout=TIMEOUT, env=env, check=False
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise BuildError(f"Git didn't run: {exc}") from exc
    if done.returncode and ok:
        lines = done.stderr.decode(errors="replace").strip().splitlines()
        raise BuildError("\n".join(lines[-6:]) or f"git {args[0]} failed")
    return done.stdout


def git_line(cwd: Path, *args: str, ok: bool = True) -> str:
    return run_git(cwd, *args, ok=ok).decode(errors="replace").strip()
