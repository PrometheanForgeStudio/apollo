"""Knowing, designing and planning the game: its overview, design pages and tasks."""

import os
import subprocess
from typing import Literal

from pydantic_ai import ModelRetry, RunContext

from hephaestus_server.process import PipelineError
from muse_studio import task_list
from muse_studio.projects import Project
from prometheus.studio import builds, design, overview, play
from prometheus.studio.agent_context import active_project, audit_call
from prometheus.studio.names import HOME
from prometheus.tooling import ToolContext

REFUSALS = (ValueError, PipelineError)

FILES_SHOWN = 400
_SKIPPED = {HOME, ".git", ".godot", "node_modules", "Library", "Intermediate", "Saved", "Binaries"}
_SIDECARS = (".uid", ".import", ".meta")


def _files(project: Project) -> list[str]:
    found: list[str] = []
    for root, dirs, files in os.walk(project.folder or "."):
        dirs[:] = sorted(d for d in dirs if d not in _SKIPPED and not d.startswith("."))
        rel = os.path.relpath(root, project.folder)
        for name in sorted(files):
            if not name.endswith(_SIDECARS) and not name.startswith("."):
                found.append(name if rel == "." else f"{rel}/{name}".replace(os.sep, "/"))
                if len(found) == FILES_SHOWN:
                    return [*found, "(more files not shown)"]
    return found


def _engine(project: Project) -> dict | None:
    found = overview.engine(project)
    # A project file doesn't always say: then it is the Godot that would run it.
    if found and found.get("id") == "godot" and not found.get("version"):
        try:
            program = play.program(project)
            out = subprocess.run(
                [program, "--version"], capture_output=True, text=True, timeout=30
            ).stdout.strip()
        except (OSError, subprocess.SubprocessError, ValueError, PipelineError):
            return found
        return {**found, "installed_version": out or None}
    return found


def game_overview(ctx: RunContext[ToolContext]) -> dict:
    """Everything about the open game in one place: its engine, brief, design pages, tasks, files,
    export presets and what is running. Call it first when working on a game, then read the design
    pages that matter with read_design.
    """
    project = active_project(ctx)
    try:
        if not project.folder:
            raise ModelRetry("No game folder is open: the person opens one in Settings, Projects")
        branches = builds.open_builds(ctx.deps.data_dir, project)
        stuck = builds.blocked(ctx.deps.data_dir, project)
        status = play.status(ctx.deps.data_dir, project)
        items = task_list.tasks(project)
        checks = play.task_checks(ctx.deps.data_dir, project, items)
        return {
            "folder": str(project.folder),
            "engine": _engine(project),
            "brief": overview.brief(project),
            "design_pages": design.pages(project),
            "design_pages_not_written": sorted(
                set(design.SUGGESTED) - {p["name"] for p in design.pages(project)}
            ),
            "tasks": [
                {
                    **t,
                    "build": branches.get(t.get("id")),
                    "waits_for": task_list.waiting_for(t, items),
                    "blocked": branches.get(t.get("id")) in stuck,
                    **({"checks": checks[t["id"]]} if t.get("id") in checks else {}),
                }
                for t in items
            ],
            "files": _files(project),
            "has_tests": status["has_tests"],
            "has_simulation": status["has_simulation"],
            "runs_without_asking": status["unattended"],
            "export_presets": [p["name"] for p in status["presets"]],
            "running": status["run"],
        }
    except REFUSALS as exc:
        raise ModelRetry(str(exc)) from None


def read_design(ctx: RunContext[ToolContext], page: str = "") -> str:
    """The game's design document.

    Args:
        page: One page's name, from game_overview. Leave out to read the brief and every page.
    """
    project = active_project(ctx)
    try:
        if page:
            return design.read(project, page) or (
                f"Not written yet. {design.SUGGESTED.get(page, '')}".strip()
            )
        parts = [f"# Brief\n\n{overview.brief(project) or 'Not written yet.'}"]
        for found in design.pages(project):
            parts.append(
                f"# {found['title']} ({found['name']})\n\n" + design.read(project, found["name"])
            )
        return "\n\n".join(parts)[: design.MAX_CHARS]
    except REFUSALS as exc:
        raise ModelRetry(str(exc)) from None


def write_design(ctx: RunContext[ToolContext], page: str, text: str) -> str:
    """Write one page of the design document, replacing what it holds. Read the page first and keep
    what the person wrote unless they asked to change it.

    Args:
        page: Lower case with dashes, like mechanics or core-loop. "brief" is the game's brief.
        text: The whole page, in Markdown. Empty removes the page.
    """
    project = active_project(ctx)
    try:
        if page == "brief":
            overview.set_brief(project, text[:20_000])
        else:
            design.write(project, page, text)
    except REFUSALS as exc:
        raise ModelRetry(str(exc)) from None
    audit_call(ctx, "studio.design.write", page)
    return "Saved."


def edit_design(ctx: RunContext[ToolContext], page: str, old: str, new: str) -> str:
    """Change one passage of a design page, leaving the rest as it is.

    Args:
        page: The page's name, or "brief".
        old: The text to replace, exactly as the page has it, occurring once.
        new: What goes in its place.
    """
    project = active_project(ctx)
    try:
        if page == "brief":
            text = design.replaced(overview.brief(project), old, new)
            overview.set_brief(project, text[:20_000])
        else:
            design.write(project, page, design.replaced(design.read(project, page), old, new))
    except REFUSALS as exc:
        raise ModelRetry(str(exc)) from None
    audit_call(ctx, "studio.design.write", page)
    return "Saved."


def plan_task(
    ctx: RunContext[ToolContext],
    title: str,
    priority: Literal["low", "medium", "high"],
    depends_on: list[str],
    detail: str = "",
    criteria: list[str] | None = None,
    role: str = "",
    subtasks: list[str] | None = None,
) -> dict:
    """Add a task to the game's list. Make each one small enough to build and check on its own.

    Work that has to outlast your reply goes here, with a role, and not only to a helper.

    Args:
        title: What to do, in one line.
        detail: The design page it comes from and what to build.
        criteria: What has to be true for it to work, one checkable statement each, like
            "the player cannot jump again before landing".
        role: Who on the team does it, from list_team.
        priority: How soon it matters: high for what the next playable version needs, low for what
            can wait.
        depends_on: Ids of tasks that have to be done first, such as one that makes what this one
            uses or changes the same files. An empty list only when it can start now.
        subtasks: Smaller steps of this task, one line each, ticked off as they are done.
    """
    try:
        task = task_list.add_task(
            active_project(ctx),
            title,
            detail=detail,
            criteria=criteria,
            role=role,
            depends_on=depends_on,
            priority=priority,
            subtasks=[{"title": s} for s in subtasks or []],
        )
    except REFUSALS as exc:
        raise ModelRetry(str(exc)) from None
    audit_call(ctx, "studio.task.add", task["id"])
    return task


def update_task(
    ctx: RunContext[ToolContext],
    task_id: str,
    status: Literal["", "todo", "doing", "done"] = "",
    title: str = "",
    detail: str = "",
    remove: bool = False,
    criteria: list[str] | None = None,
    role: str | None = None,
    depends_on: list[str] | None = None,
    priority: Literal["", "low", "medium", "high"] | None = None,
    subtasks: list[dict] | None = None,
    assets: list[str] | None = None,
) -> str:
    """Change a task: where it stands, its words, or take it off the list. A task built on a branch
    is marked done when the person merges it, so don't mark that one yourself. Leave out what
    stays as it is.

    Args:
        task_id: From game_overview.
        status: todo, doing or done.
        title: A new title.
        detail: A new detail, replacing the old one.
        remove: Take the task off the list.
        criteria: The new acceptance criteria, replacing the old ones. Not for a task that has a
            branch: then only the person changes what it is judged by.
        role: Who on the team does it, from list_team; empty for nobody.
        depends_on: The tasks that have to be done first, replacing the old ones. Not for a task
            that has a branch.
        priority: How soon it matters; empty for none.
        subtasks: All of its subtasks as {"title": ..., "done": ...}, replacing the old ones.
        assets: Ids from list_assets of the assets this task is about, replacing the old ones.
    """
    project = active_project(ctx)
    try:
        if remove:
            branches = builds.open_builds(ctx.deps.data_dir, project)
            if task_id in branches:
                raise ModelRetry("That task has a branch: the person merges or discards it first")
            if not any(t.get("id") == task_id for t in task_list.tasks(project)):
                raise ModelRetry("That task is gone")
            task_list.remove_task(project, task_id)
        else:
            if criteria is not None and task_id in builds.open_builds(ctx.deps.data_dir, project):
                raise ModelRetry("That task has a branch: only the person changes its criteria")
            if depends_on is not None and task_id in builds.open_builds(ctx.deps.data_dir, project):
                raise ModelRetry("That task has a branch: only the person changes its dependencies")
            changed = (criteria, role, depends_on, priority, subtasks, assets)
            if title or detail or any(v is not None for v in changed):
                task_list.edit_task(
                    project,
                    task_id,
                    title,
                    detail or None,
                    criteria,
                    role,
                    depends_on,
                    priority=priority,
                    subtasks=subtasks,
                    assets=assets,
                )
            if status in ("doing", "done"):
                items = task_list.tasks(project)
                task = next((t for t in items if t.get("id") == task_id), {})
                if task_list.waiting_for(task, items):
                    raise ModelRetry("That task waits for others that aren't done")
            if status:
                task_list.set_status(project, task_id, status)
    except REFUSALS as exc:
        raise ModelRetry(str(exc)) from None
    audit_call(ctx, "studio.task.remove" if remove else "studio.task.update", task_id)
    return "Saved."
