"""The open project's overview: its engine, the game's brief and its task list.

    <folder>/apollo/brief.md     what the game is, in the person's words
    <folder>/apollo/tasks.json   what is left to do
    <folder>/apollo/design/      how it works (see design.py)

Both are files in the project, so they can be committed with the game.
"""

import json
import logging
import threading
import uuid
from datetime import UTC, datetime
from pathlib import Path

from prometheus.studio.pipeline import PipelineError, run_json
from prometheus.studio.projects import HOME, Project, ProjectError

log = logging.getLogger(__name__)

SCHEMA = "apollo.tasks/1"
STATUSES = ("todo", "doing", "done")
MAX_CRITERIA = 20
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


def add_task(
    project: Project,
    title: str,
    note: dict | None = None,
    detail: str = "",
    criteria: list[str] | None = None,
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
    if note:
        task["notes"] = [note]
    with _lock:
        _save(project, [*tasks(project), task])
    return task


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
    detail: str = "",
    criteria: list[str] | None = None,
) -> None:
    """Reword a task. What is left out stays as it was; an empty list of criteria clears them."""
    with _lock:
        items = tasks(project)
        for task in items:
            if task.get("id") == task_id:
                if title.strip():
                    task["title"] = title.strip()
                if detail.strip():
                    task["detail"] = detail.strip()[:4000]
                if criteria is not None:
                    task["criteria"] = _criteria(criteria)
                _save(project, items)
                return
    raise ProjectError("That task is gone")


def remove_task(project: Project, task_id: str) -> None:
    with _lock:
        _save(project, [t for t in tasks(project) if t.get("id") != task_id])
