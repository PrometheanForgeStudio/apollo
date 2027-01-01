"""Files from elsewhere: fetched with Git to a folder, and hashed so that a change shows.

Nothing here runs or imports what it fetches. Used by prometheus.plugins and prometheus.catalog.
"""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import stat
import subprocess
from collections.abc import Callable
from pathlib import Path

COMMIT = re.compile(r"[0-9a-f]{40}")
VERSION_TAG = re.compile(r"v?(\d{1,6})\.(\d{1,6})\.(\d{1,6})")


class SourceError(ValueError):
    """Why something could not be done, in words for the person."""


def _writable(function: Callable[[str], None], path: str, _error: object) -> None:
    os.chmod(path, stat.S_IWRITE)  # Windows leaves Git's objects read-only
    function(path)


def remove(path: Path) -> None:
    if path.exists():
        shutil.rmtree(path, onexc=_writable)


def git(*args: str, cwd: Path) -> str:
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_ALLOW_PROTOCOL": "https:ssh:file"}
    try:
        done = subprocess.run(
            # No links: what is fetched is only the files in its folder.
            ["git", "-c", "core.symlinks=false", "-c", "core.autocrlf=false", *args],
            cwd=cwd,
            env=env,
            capture_output=True,
            text=True,
            timeout=600,
        )
    except FileNotFoundError as exc:
        raise SourceError("Git is not installed on the server") from exc
    except subprocess.TimeoutExpired as exc:
        raise SourceError("Git took too long") from exc
    if done.returncode:
        raise SourceError(f"Git: {done.stderr.strip()[-300:]}")
    return done.stdout.strip()


def _refuse_options(*given: str) -> None:
    if any(value.startswith("-") for value in given):
        raise SourceError("That is not a repository address")


def _commit_of(wanted: str, repo: Path) -> str | None:
    try:
        return git("rev-parse", "--verify", "--quiet", f"{wanted}^{{commit}}", cwd=repo)
    except SourceError:
        return None


def fetch(address: str, ref: str, into: Path, *, branches: bool = False) -> tuple[str, str]:
    """Puts the files of `ref` in `into`, without Git's own folder. Returns (commit, ref).

    A branch moves, so it is taken only with `branches`, and then no `ref` means the
    repository's default one."""
    _refuse_options(address, ref)
    git("clone", "--quiet", "--no-checkout", "--", address, str(into), cwd=into.parent)
    if branches and not ref:
        head = git("symbolic-ref", "--short", "refs/remotes/origin/HEAD", cwd=into)
        ref = head.removeprefix("origin/")
    if COMMIT.fullmatch(ref):
        commit = _commit_of(ref, into)
    else:
        commit = _commit_of(f"refs/tags/{ref}", into)
        if commit is None and branches:
            commit = _commit_of(f"refs/remotes/origin/{ref}", into)
    if commit is None:
        kinds = "a branch, a tag or a commit" if branches else "a tag or a commit"
        raise SourceError(f"{ref} is not {kinds} of that repository")
    git("checkout", "--quiet", "--detach", commit, cwd=into)
    remove(into / ".git")
    return commit, ref


def _version(tag: str) -> tuple[int, ...] | None:
    found = VERSION_TAG.fullmatch(tag)
    return tuple(int(part) for part in found.groups()) if found else None


def latest(address: str, ref: str, cwd: Path) -> tuple[str, str]:
    """(commit, ref) that `ref` stands for now. A version tag stands for the newest version
    tag, a branch or another tag for where it points, a commit for itself."""
    _refuse_options(address, ref)
    if COMMIT.fullmatch(ref):
        return ref, ref
    listed = git("ls-remote", "--heads", "--tags", "--", address, cwd=cwd)
    found = dict(reversed(line.split("\t", 1)) for line in listed.splitlines() if "\t" in line)
    tags = {
        name.removeprefix("refs/tags/"): commit
        for name, commit in found.items()
        if name.startswith("refs/tags/") and not name.endswith("^{}")
    }
    # An annotated tag's own line is the tag object; the `^{}` line is its commit.
    tags = {tag: found.get(f"refs/tags/{tag}^{{}}", commit) for tag, commit in tags.items()}
    if ref in tags:
        if _version(ref):
            ref = max((tag for tag in tags if _version(tag)), key=_version)
        return tags[ref], ref
    if commit := found.get(f"refs/heads/{ref}"):
        return commit, ref
    raise SourceError(f"{ref} is no longer in that repository")


def digest(root: Path, what: str, max_files: int, max_bytes: int) -> tuple[str, dict, int]:
    """(hash, each file's hash, bytes) of everything under `root`."""
    entries = sorted(
        (path.relative_to(root).as_posix(), path) for path in root.rglob("*") if not path.is_dir()
    )
    if len(entries) > max_files:
        raise SourceError(f"A {what} may hold {max_files} files at most")
    whole, size, each = hashlib.sha256(), 0, {}
    for name, path in entries:
        if path.is_symlink() or not path.is_file():
            raise SourceError(f"{name} is not a plain file")
        size += path.stat().st_size
        if size > max_bytes:
            raise SourceError(f"A {what} may be {max_bytes // 1024 // 1024} MB at most")
        with path.open("rb") as file:
            content = hashlib.file_digest(file, "sha256").hexdigest()
        each[name] = content
        whole.update(f"{name}\0{content}\n".encode())
    return whole.hexdigest(), each, size
