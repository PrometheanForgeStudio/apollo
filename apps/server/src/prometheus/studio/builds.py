"""A task's code changes: a Git branch of the game, in a working copy of its own (ADR 0009).

    <data dir>/studio/builds.json            which branch belongs to which task and chats
    <data dir>/studio/worktrees/<id>/        the branch, checked out away from the game folder

The agent in a task's chat works in the working copy. The person reads the diff and merges it, as
one commit, into the branch the game folder is on. What is merged is what was shown: nothing
under `apollo/`, and no file Apollo itself put in the copy. Apollo never pushes.
"""

import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import uuid
from pathlib import Path

from prometheus.studio import overview
from prometheus.studio.projects import HOME, Project

TIMEOUT = 120
MAX_FAILED_TESTS = 3
"""Test runs that may fail in a row before the branch is blocked for agents."""
EVIDENCE_CHARS = 4000
SHOWN_CHARS = 400_000
OURS = (HOME, ".opencode/plugins/app-tool-search.js", ".godot")
"""What Apollo writes itself, so never part of a task's change."""
_THEIRS = (".", *(f":(exclude){path}" for path in OURS))
# Without these, the person's own settings could change the shape of a patch.
_PATCH = (
    "diff",
    "--cached",
    "--no-renames",
    "--no-ext-diff",
    "--no-textconv",
    "--no-color",
    "--src-prefix=a/",
    "--dst-prefix=b/",
)
_lock = threading.Lock()


class BuildError(ValueError):
    pass


def _git(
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


def _line(cwd: Path, *args: str, ok: bool = True) -> str:
    return _git(cwd, *args, ok=ok).decode(errors="replace").strip()


def code(folder: Path) -> dict | None:
    """Which code is in `folder`: its commit, whether files differ from it, and a fingerprint of
    what is there, committed or not. None when the folder isn't a Git repository with a commit.
    The same files give the same fingerprint in the game folder and in a branch's copy."""
    try:
        top = _line(folder, "rev-parse", "--show-toplevel", ok=False)
        commit = _line(folder, "rev-parse", "--verify", "--quiet", "HEAD", ok=False)
        if not top or Path(top).resolve() != folder.resolve() or not commit:
            return None
        real = folder / _line(folder, "rev-parse", "--git-path", "index")
        with tempfile.TemporaryDirectory() as tmp:
            # A copy of the index, so the person's staged files stay as they are. It keeps its
            # time, so Git only reads the files that changed.
            index = Path(tmp) / "index"
            if real.is_file():
                shutil.copy2(real, index)
            _git(folder, "add", "--all", index=index)
            _git(folder, "rm", "-r", "-q", "--cached", "--ignore-unmatch", "--", *OURS, index=index)
            tree = _git(folder, "write-tree", index=index).decode().strip()
        changed = _git(folder, "status", "--porcelain", "--", *_THEIRS)
    except (BuildError, OSError):
        return None
    return {"commit": commit, "tree": tree, "uncommitted": bool(changed)}


def _file(data_dir: Path) -> Path:
    return data_dir / "studio" / "builds.json"


def _read(data_dir: Path) -> list[dict]:
    path = _file(data_dir)
    try:
        return json.loads(path.read_text("utf-8"))
    except FileNotFoundError:
        return []
    except (OSError, ValueError) as exc:
        # Losing this would lose track of branches with work on them.
        raise BuildError(f"Can't read {path}: fix or move it") from exc


def _write(data_dir: Path, builds: list[dict]) -> None:
    path = _file(data_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_suffix(".partial")
    partial.write_text(json.dumps(builds, indent=2) + "\n", "utf-8")
    partial.replace(path)


def _save(data_dir: Path, build: dict) -> None:
    others = [b for b in _read(data_dir) if b["id"] != build["id"]]
    _write(data_dir, [*others, build])


def open_builds(data_dir: Path, project: Project) -> dict[str, str]:
    """The open build of each of the project's tasks, by task id."""
    return {
        b["task_id"]: b["id"]
        for b in _read(data_dir)
        if b["project"] == project.name and b["status"] == "open"
    }


def get(data_dir: Path, project: Project, build_id: str) -> dict:
    for build in _read(data_dir):
        if build["id"] == build_id and build["project"] == project.name:
            return build
    raise BuildError("That branch is gone")


def _open(data_dir: Path, project: Project, build_id: str) -> tuple[dict, Path, Path]:
    build = get(data_dir, project, build_id)
    if build["status"] != "open":
        raise BuildError(f"This branch was already {build['status']}")
    game, copy = project.folder, Path(build["worktree"])
    if not game or not game.is_dir() or not copy.is_dir():
        raise BuildError("The game folder or the branch's working copy is missing")
    return build, game, copy


def _repository(project: Project) -> tuple[Path, str]:
    """The game folder and the branch it is on, if an agent may work on it."""
    game = project.folder
    if not game or not game.is_dir():
        raise BuildError("Open a folder first")
    top = _line(game, "rev-parse", "--show-toplevel", ok=False)
    if not top or Path(top).resolve() != game.resolve():
        raise BuildError("Make this folder a Git repository first: agents only work on a branch")
    if not _line(game, "rev-parse", "--verify", "--quiet", "HEAD", ok=False):
        raise BuildError("Make a first commit, so there is something to branch from")
    branch = _line(game, "symbolic-ref", "--quiet", "--short", "HEAD", ok=False)
    if not branch:
        raise BuildError("The game folder isn't on a branch: switch to one first")
    return game, branch


def start(data_dir: Path, project: Project, task_id: str) -> dict:
    """The task's branch, made from the game folder's current commit the first time."""
    task = next((t for t in overview.tasks(project) if t.get("id") == task_id), None)
    if not task:
        raise BuildError("That task is gone")
    with _lock:
        if found := open_builds(data_dir, project).get(task_id):
            return get(data_dir, project, found)
        items = overview.tasks(project)
        if waiting := overview.waiting_for(task, items):
            titles = ", ".join(str(t["title"]) for t in items if t.get("id") in waiting)
            raise BuildError(f"This task waits for: {titles}")
        game, base_branch = _repository(project)
        build_id = uuid.uuid4().hex[:8]
        words = re.sub(r"[^a-z0-9]+", "-", str(task["title"]).lower()).strip("-")[:30]
        branch = f"apollo/{build_id}-{words.strip('-') or 'task'}"
        copy = data_dir.resolve() / "studio" / "worktrees" / build_id
        copy.parent.mkdir(parents=True, exist_ok=True)
        _git(game, "worktree", "add", "-b", branch, str(copy), "HEAD")
        build = {
            "id": build_id,
            "project": project.name,
            "task_id": task_id,
            "title": task["title"],
            "branch": branch,
            "base_branch": base_branch,
            "worktree": str(copy),
            "status": "open",
            "conversations": {},
        }
        _save(data_dir, build)
    overview.set_status(project, task_id, "doing")
    return build


def link(data_dir: Path, project: Project, build_id: str, user_id: int, chat: str) -> None:
    """Remember the user's chat for this build. It then runs in the branch's working copy."""
    with _lock:
        build = get(data_dir, project, build_id)
        build["conversations"][str(user_id)] = chat
        _save(data_dir, build)


def ran(data_dir: Path, project: Project, build_id: str, version: str) -> None:
    """A person agreed to run the branch as it was then."""
    with _lock:
        build = get(data_dir, project, build_id)
        build["run_version"] = version
        _save(data_dir, build)


def tested(data_dir: Path, build_id: str, exit_code: int, log: str) -> None:
    """Count the branch's test runs that failed in a row. At the limit it is blocked, with what
    the last one printed, until a person lets agents try again."""
    with _lock:
        build = next((b for b in _read(data_dir) if b["id"] == build_id), None)
        if not build or build["status"] != "open":
            return
        build["failed_tests"] = build.get("failed_tests", 0) + 1 if exit_code else 0
        if not exit_code:
            build.pop("blocked", None)
        elif build["failed_tests"] >= MAX_FAILED_TESTS:
            build["blocked"] = log[-EVIDENCE_CHARS:]
        _save(data_dir, build)


def blocked(data_dir: Path, project: Project) -> set[str]:
    """The open builds that failed their tests too often."""
    return {
        b["id"]
        for b in _read(data_dir)
        if b["project"] == project.name and b["status"] == "open" and "blocked" in b
    }


def retry(data_dir: Path, project: Project, build_id: str) -> None:
    """A person lets agents work on a blocked branch again."""
    with _lock:
        build = get(data_dir, project, build_id)
        build.pop("blocked", None)
        build["failed_tests"] = 0
        _save(data_dir, build)


def chat_root(data_dir: Path, conversation_id: str) -> Path | None:
    """Where the chat's agent works, or None for a chat that isn't a task's. A closed task's chat
    keeps pointing at its removed copy, so it can never fall back to the game folder."""
    build = of_chat(data_dir, conversation_id)
    return Path(build["worktree"]) if build else None


def of_chat(data_dir: Path, conversation_id: str) -> dict | None:
    """The build a chat belongs to."""
    return next(
        (b for b in _read(data_dir) if conversation_id in b["conversations"].values()), None
    )


def _stage(game_branch: str, copy: Path) -> tuple[str, bytes]:
    """Stage everything in the working copy. Returns where it left the game's branch, and the
    patch from there."""
    _git(copy, "add", "--all")
    base = _line(copy, "merge-base", "HEAD", f"refs/heads/{game_branch}")
    return base, _git(copy, *_PATCH, "--binary", "--full-index", base, "--", *_THEIRS)


def changes(data_dir: Path, project: Project, build_id: str) -> dict:
    """What the branch changes, for review. `version` names exactly this, for `merge`."""
    build = get(data_dir, project, build_id)
    shown = {k: build[k] for k in ("id", "task_id", "title", "branch", "base_branch", "status")}
    task = next((t for t in overview.tasks(project) if t.get("id") == build["task_id"]), {})
    shown["criteria"] = task.get("criteria", [])
    shown["role"] = task.get("role", "")
    shown["failed_tests"] = build.get("failed_tests", 0)
    shown["blocked"] = build.get("blocked")
    if build["status"] != "open":
        return {**shown, "files": [], "diff": "", "truncated": False, "version": ""}
    build, _game, copy = _open(data_dir, project, build_id)
    base, patch = _stage(build["base_branch"], copy)
    names = _git(copy, *_PATCH, "--name-status", "-z", base, "--", *_THEIRS)
    parts = names.decode(errors="replace").split("\0")
    files = [{"status": s, "path": p} for s, p in zip(parts[::2], parts[1::2], strict=False)]
    diff = _git(copy, *_PATCH, base, "--", *_THEIRS).decode(errors="replace")
    return {
        **shown,
        "files": files,
        "diff": diff[:SHOWN_CHARS],
        "truncated": len(diff) > SHOWN_CHARS,
        "version": hashlib.sha256(patch).hexdigest(),
    }


def merge(data_dir: Path, project: Project, build_id: str, version: str) -> None:
    """One commit on the game's branch with what `version` showed. All or nothing."""
    with _lock:
        build, game, copy = _open(data_dir, project, build_id)
        _, on = _repository(project)
        if on != build["base_branch"]:
            raise BuildError(f"Switch the game folder to {build['base_branch']} to merge")
        if _git(game, "diff", "--cached", "--name-only") or _git(
            game, "diff", "--name-only", "--", *_THEIRS
        ):
            raise BuildError("The game folder has uncommitted changes: commit or stash them first")
        _, patch = _stage(build["base_branch"], copy)
        if not patch:
            raise BuildError("The branch changes nothing")
        if hashlib.sha256(patch).hexdigest() != version:
            raise BuildError("The branch changed since you read it: read it again")
        try:
            _git(game, "apply", "--index", "--3way", "--whitespace=nowarn", "-", stdin=patch)
            _git(game, "commit", "-m", build["title"])
        except BuildError as exc:
            # Safe: nothing was staged or modified before, and this keeps unrelated edits.
            _git(game, "reset", "--merge", ok=False)
            raise BuildError(f"Couldn't merge, nothing was changed:\n{exc}") from exc
        _close(data_dir, game, build, "merged")
    overview.set_status(project, build["task_id"], "done")


def discard(data_dir: Path, project: Project, build_id: str) -> None:
    with _lock:
        build = get(data_dir, project, build_id)
        if build["status"] != "open" or not project.folder:
            raise BuildError("There is no open branch to discard")
        _close(data_dir, project.folder, build, "discarded")
    if any(t.get("id") == build["task_id"] for t in overview.tasks(project)):
        overview.set_status(project, build["task_id"], "todo")


def _close(data_dir: Path, game: Path, build: dict, status: str) -> None:
    _git(game, "worktree", "remove", "--force", build["worktree"], ok=False)
    shutil.rmtree(build["worktree"], ignore_errors=True)
    _git(game, "worktree", "prune", ok=False)
    _git(game, "branch", "-D", build["branch"], ok=False)
    build["status"] = status
    _save(data_dir, build)


# ------------------------------------------------------------------------------ a new game

SCENE = '[gd_scene format=3]\n\n[node name="Main" type="Node2D"]\n'


WEB_TEMPLATE = Path(__file__).with_name("web_template")
UNREAL_TEMPLATE = Path(__file__).with_name("unreal_template")
MODULE_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,19}")
"""An Unreal game's name is also its C++ module's."""


def _from_template(template: Path, folder: Path, names: dict[str, str]) -> None:
    """Copy a template, filling the placeholders in its paths and files."""

    def fill(text: str) -> str:
        for key, value in names.items():
            text = text.replace(key, value)
        return text

    for source in sorted(template.rglob("*")):
        if source.is_file():
            target = folder / fill(source.relative_to(template).as_posix())
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(fill(source.read_text("utf-8")), "utf-8")


def new_project(parent: Path, name: str, engine: str, version: str = "") -> Path:
    """A minimal game in a new folder, as a Git repository with one commit."""
    name = name.strip()
    if engine == "unreal" and not MODULE_NAME.fullmatch(name):
        raise BuildError(
            "An Unreal game's name is up to 20 letters, digits and _, not starting with a digit"
        )
    if not name or name.startswith(".") or re.search(r'[\\/:*?"<>|\x00-\x1f]', name):
        raise BuildError("Give the game a name that works as a folder name")
    if not parent.is_absolute() or not parent.is_dir():
        raise BuildError("Choose an existing folder (absolute path)")
    folder = parent / name
    if folder.exists() and (not folder.is_dir() or any(folder.iterdir())):
        raise BuildError(f"{folder} already exists and isn't empty")
    folder.mkdir(exist_ok=True)
    if engine == "threejs":
        shutil.copytree(WEB_TEMPLATE, folder, dirs_exist_ok=True)
        ignored = "node_modules/\ndist/\n"
    elif engine == "unreal":
        _from_template(UNREAL_TEMPLATE, folder, {"__NAME__": name, "__VERSION__": version})
        ignored = "Binaries/\nIntermediate/\nSaved/\nDerivedDataCache/\n*.xcworkspace\n"
    else:
        settings = (
            "config_version=5\n\n[application]\n\n"
            f'config/name="{name}"\nrun/main_scene="res://main.tscn"\n'
        )
        (folder / "project.godot").write_text(settings, "utf-8")
        (folder / "main.tscn").write_text(SCENE, "utf-8")
        ignored = ".godot/\n"
    (folder / ".gitignore").write_text(ignored, "utf-8")
    _git(folder, "init", "--quiet")
    _git(folder, "add", "--all")
    _git(folder, "commit", "--quiet", "-m", "chore: new game")
    return folder
