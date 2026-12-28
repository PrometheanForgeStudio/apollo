"""The open project's overview: its engine, the game's brief and its task list.

    <folder>/apollo/brief.md     what the game is, in the person's words
    <folder>/apollo/tasks.json   what is left to do
    <folder>/apollo/design/      how it works (see design.py)

Both are files in the project, so they can be committed with the game.
"""

import hashlib
import json
import logging
import threading
import uuid
from datetime import UTC, datetime
from pathlib import Path

from prometheus.studio import team
from prometheus.studio.pipeline import PipelineError, run_json
from prometheus.studio.projects import HOME, Project, ProjectError

log = logging.getLogger(__name__)

SCHEMA = "apollo.tasks/1"
STATUSES = ("todo", "doing", "done")
MAX_CRITERIA = 20
PRIORITIES = ("low", "medium", "high")
MAX_SUBTASKS = 50
MAX_LINKS = 50
_lock = threading.Lock()


def _home(project: Project) -> Path:
    if not project.folder or not project.folder.is_dir():
        raise ProjectError("Open a folder first")
    return project.folder / HOME


def _write(path: Path, text: str) -> None:
    tmp = path.with_name(f"{path.name}.tmp")
    tmp.write_text(text, "utf-8")
    tmp.replace(path)


def engine(project: Project) -> dict | None:
    """The game's engine, detected by the pipeline, which also records it in project.json."""
    if not project.folder or not project.folder.is_dir():
        return None
    try:
        return run_json(project, "asset", "engine")["engine"]
    except PipelineError:
        log.warning("couldn't detect the engine of %s", project.folder, exc_info=True)
        return None


def unreal_version(project: Project) -> str:
    """The newest installed Unreal, for a new game; empty when there is none."""
    try:
        found = run_json(project, "asset", "unreal-engines")["engines"]
    except PipelineError:
        log.warning("couldn't look for Unreal", exc_info=True)
        return ""
    return found[0] if found else ""


def brief(project: Project) -> str:
    path = _home(project) / "brief.md"
    try:
        return path.read_text("utf-8")
    except FileNotFoundError:
        return ""
    except (OSError, UnicodeDecodeError) as exc:
        raise ProjectError(f"Can't read {path}") from exc


def set_brief(project: Project, text: str) -> None:
    _write(_home(project) / "brief.md", text)


def tasks(project: Project) -> list[dict]:
    path = _home(project) / "tasks.json"
    try:
        data = json.loads(path.read_text("utf-8"))
    except FileNotFoundError:
        return []
    except (OSError, ValueError) as exc:
        # Never treated as empty: the next change would write over the person's list.
        raise ProjectError(f"Can't read {path}: fix or move it") from exc
    found = data.get("tasks") if isinstance(data, dict) else None
    if not isinstance(found, list) or data.get("schema") != SCHEMA:
        raise ProjectError(f"{path} isn't an Apollo task list: fix or move it")
    return found


def _save(project: Project, items: list[dict]) -> None:
    text = json.dumps({"schema": SCHEMA, "tasks": items}, indent=2, ensure_ascii=False)
    _write(_home(project) / "tasks.json", text + "\n")


def _criteria(items: list[str]) -> list[str]:
    """One checkable statement each: what has to be true for the task to count as working."""
    return [line.strip()[:300] for line in items if line.strip()][:MAX_CRITERIA]


def check_key(criterion: str) -> str:
    """What a test names a criterion by. Made from its words, so a changed criterion is one that
    no test has checked yet."""
    return hashlib.sha256(criterion.encode()).hexdigest()[:8]


def _subtasks(items: list[dict]) -> list[dict]:
    found = [
        {"title": str(i.get("title", "")).strip()[:300], "done": bool(i.get("done"))} for i in items
    ]
    return [i for i in found if i["title"]][:MAX_SUBTASKS]


def _priority(value: str) -> str:
    if value and value not in PRIORITIES:
        raise ProjectError(f"A priority is one of {', '.join(PRIORITIES)}")
    return value


def add_task(
    project: Project,
    title: str,
    note: dict | None = None,
    detail: str = "",
    criteria: list[str] | None = None,
    role: str = "",
    depends_on: list[str] | None = None,
    priority: str = "",
    subtasks: list[dict] | None = None,
) -> dict:
    title = title.strip()
    if not title:
        raise ProjectError("Give the task a title")
    task = {
        "id": uuid.uuid4().hex[:8],
        "title": title,
        "status": "todo",
        "created_at": datetime.now(UTC).isoformat(timespec="seconds"),
    }
    if detail.strip():
        task["detail"] = detail.strip()[:4000]
    if found := _criteria(criteria or []):
        task["criteria"] = found
    if _priority(priority):
        task["priority"] = priority
    if found_steps := _subtasks(subtasks or []):
        task["subtasks"] = found_steps
    if note:
        task["notes"] = [note]
    if role:
        task["role"] = _role(project, role)
    with _lock:
        items = tasks(project)
        if depends_on:
            task["depends_on"] = _dependencies(items, task["id"], depends_on)
        _save(project, [*items, task])
    return task


def _role(project: Project, name: str) -> str:
    found = team.roles(project)
    if name not in found:
        raise ProjectError(f"There is no role {name!r}: use one of {', '.join(sorted(found))}")
    return name


def _dependencies(items: list[dict], task_id: str, wanted: list[str]) -> list[str]:
    """`wanted` without repeats, if it names other tasks and none of them leads back here."""
    known = {t.get("id"): t for t in items}
    found = list(dict.fromkeys(wanted))
    if missing := [i for i in found if i not in known or i == task_id]:
        raise ProjectError(f"A task depends on other tasks in the list, not on {missing}")
    seen: set[str] = set()
    ahead = list(found)
    while ahead:
        at = ahead.pop()
        if at == task_id:
            raise ProjectError("Those dependencies go in a circle")
        if at not in seen:
            seen.add(at)
            ahead += known.get(at, {}).get("depends_on", [])
    return found


def waiting_for(task: dict, items: list[dict]) -> list[str]:
    """The tasks that have to be done before this one can start. A removed one no longer counts."""
    open_ids = {t.get("id") for t in items if t.get("status") != "done"}
    return [i for i in task.get("depends_on", []) if i in open_ids]


def add_note(project: Project, task_id: str, note: dict) -> dict:
    with _lock:
        items = tasks(project)
        for task in items:
            if task.get("id") == task_id:
                task["notes"] = [*task.get("notes", []), note]
                _save(project, items)
                return task
    raise ProjectError("That task is gone")


def set_status(project: Project, task_id: str, status: str) -> None:
    with _lock:
        items = tasks(project)
        for task in items:
            if task.get("id") == task_id:
                task["status"] = status
                _save(project, items)
                return
    raise ProjectError("That task is gone")


def edit_task(
    project: Project,
    task_id: str,
    title: str = "",
    detail: str | None = None,
    criteria: list[str] | None = None,
    role: str | None = None,
    depends_on: list[str] | None = None,
    priority: str | None = None,
    assignee: str | None = None,
    subtasks: list[dict] | None = None,
    assets: list[str] | None = None,
) -> None:
    """Change a task. What is left out stays as it was; an empty value clears it, except for
    the title."""
    with _lock:
        items = tasks(project)
        for task in items:
            if task.get("id") == task_id:
                if title.strip():
                    task["title"] = title.strip()
                if detail is not None:
                    task["detail"] = detail.strip()[:4000]
                if criteria is not None:
                    task["criteria"] = _criteria(criteria)
                if role is not None:
                    task["role"] = _role(project, role) if role else ""
                if depends_on is not None:
                    task["depends_on"] = _dependencies(items, task_id, depends_on)
                if priority is not None:
                    task["priority"] = _priority(priority)
                if assignee is not None:
                    task["assignee"] = assignee.strip()[:80]
                if subtasks is not None:
                    task["subtasks"] = _subtasks(subtasks)
                if assets is not None:
                    links = dict.fromkeys(a.strip()[:200] for a in assets if a.strip())
                    task["assets"] = list(links)[:MAX_LINKS]
                _save(project, items)
                return
    raise ProjectError("That task is gone")


def remove_task(project: Project, task_id: str) -> None:
    with _lock:
        _save(project, [t for t in tasks(project) if t.get("id") != task_id])
