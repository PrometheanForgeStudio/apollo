"""What an agent can do with the game itself: know it, design it, plan it, run it and play it.

Running and exporting execute the game's code, so they ask the admin in the chat each time.
Playing a game that is already running does not.
"""

import os
import time
from typing import Any, Literal

from pydantic import BaseModel, Field
from pydantic_ai import BinaryContent, ModelRetry, RunContext, Tool
from sqlmodel import Session

from prometheus import audit
from prometheus.studio import builds, design, overview, play
from prometheus.studio.pipeline import PipelineError
from prometheus.studio.projects import HOME, Project, ProjectStore
from prometheus.tooling import ToolContext

PROPOSES = {"proposes": True}
_REFUSALS = (ValueError, PipelineError)
FILES_SHOWN = 400
_SKIPPED = {HOME, ".git", ".godot", "node_modules", "Library", "Intermediate", "Saved", "Binaries"}
_SKIPPED |= {"Temp", "DerivedDataCache", "dist", "export"}
_SIDECARS = (".uid", ".import", ".meta")


def _project(ctx: RunContext[ToolContext]) -> Project:
    return ProjectStore(ctx.deps.data_dir).active()


def _record(ctx: RunContext[ToolContext], action: str, target: str) -> None:
    with Session(ctx.deps.engine) as db:
        audit.record(db, ctx.deps.username, f"{action}.assistant", target)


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


def game_overview(ctx: RunContext[ToolContext]) -> dict:
    """Everything about the open game in one place: its engine, brief, design pages, tasks, files,
    export presets and what is running. Call it first when working on a game, then read the design
    pages that matter with read_design.
    """
    project = _project(ctx)
    try:
        if not project.folder:
            raise ModelRetry("No game folder is open: the person opens one in Settings, Projects")
        branches = builds.open_builds(ctx.deps.data_dir, project)
        status = play.status(ctx.deps.data_dir, project)
        return {
            "folder": str(project.folder),
            "engine": overview.engine(project),
            "brief": overview.brief(project),
            "design_pages": design.pages(project),
            "design_pages_not_written": sorted(
                set(design.SUGGESTED) - {p["name"] for p in design.pages(project)}
            ),
            "tasks": [{**t, "build": branches.get(t.get("id"))} for t in overview.tasks(project)],
            "files": _files(project),
            "has_tests": status["has_tests"],
            "export_presets": [p["name"] for p in status["presets"]],
            "running": status["run"],
        }
    except _REFUSALS as exc:
        raise ModelRetry(str(exc)) from None


def read_design(ctx: RunContext[ToolContext], page: str = "") -> str:
    """The game's design document.

    Args:
        page: One page's name, from game_overview. Leave out to read the brief and every page.
    """
    project = _project(ctx)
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
    except _REFUSALS as exc:
        raise ModelRetry(str(exc)) from None


def write_design(ctx: RunContext[ToolContext], page: str, text: str) -> str:
    """Write one page of the design document, replacing what it holds. Read the page first and keep
    what the person wrote unless they asked to change it.

    Args:
        page: Lower case with dashes, like mechanics or core-loop. "brief" is the game's brief.
        text: The whole page, in Markdown. Empty removes the page.
    """
    project = _project(ctx)
    try:
        if page == "brief":
            overview.set_brief(project, text[:20_000])
        else:
            design.write(project, page, text)
    except _REFUSALS as exc:
        raise ModelRetry(str(exc)) from None
    _record(ctx, "studio.design.write", page)
    return "Saved."


def plan_task(ctx: RunContext[ToolContext], title: str, detail: str = "") -> dict:
    """Add a task to the game's list. Make each one small enough to build and check on its own.

    Args:
        title: What to do, in one line.
        detail: The design page it comes from, what to build, and how to tell that it works.
    """
    try:
        task = overview.add_task(_project(ctx), title, detail=detail)
    except _REFUSALS as exc:
        raise ModelRetry(str(exc)) from None
    _record(ctx, "studio.task.add", task["id"])
    return task


def update_task(
    ctx: RunContext[ToolContext], task_id: str, status: Literal["todo", "doing", "done"]
) -> str:
    """Change where a task stands. A task built on a branch is marked done when the person merges
    it, so don't mark that one yourself.

    Args:
        task_id: From game_overview.
        status: todo, doing or done.
    """
    try:
        overview.set_status(_project(ctx), task_id, status)
    except _REFUSALS as exc:
        raise ModelRetry(str(exc)) from None
    _record(ctx, "studio.task.update", task_id)
    return "Saved."


def _start(ctx: RunContext[ToolContext], kind: str, build: str, preset: str = "") -> None:
    project = _project(ctx)
    data_dir = ctx.deps.data_dir
    # The person has just approved this call, which is their yes to the branch as it is now.
    version = builds.changes(data_dir, project, build)["version"] if build else None
    play.start(data_dir, project, kind, build or None, version, True, preset)
    _record(ctx, f"studio.play.{kind}", build or project.name)


def _finished(ctx: RunContext[ToolContext]) -> dict:
    project = _project(ctx)
    while True:
        status = play.status(ctx.deps.data_dir, project)
        if not status["run"] or not status["run"]["running"]:
            return {**status["run"], "errors": status["errors"], "log": status["log"][-8000:]}
        time.sleep(0.5)


def start_game(
    ctx: RunContext[ToolContext], kind: Literal["game", "tests"] = "game", build: str = ""
) -> Any:
    """Run the game, or its tests (Godot: tests/run_tests.gd; web: npm test) and wait for those.
    The admin is asked first: it runs the game's code. Then use game_picture, game_input and
    game_log, and stop_game when done.

    Args:
        kind: game or tests.
        build: A task's build id from game_overview, to run that branch. Leave out for the game.
    """
    try:
        _start(ctx, kind, build)
        if kind == "tests":
            return _finished(ctx)
    except _REFUSALS as exc:
        raise ModelRetry(str(exc)) from None
    return "Started. Give it a few seconds, then look with game_picture."


def install_packages(ctx: RunContext[ToolContext], build: str = "") -> dict:
    """Install a web game's packages (npm install) and wait for it. The admin is asked first: it
    downloads packages and runs their install scripts. Needed once per working copy.

    Args:
        build: A task's build id, to install in that branch. Leave out for the game.
    """
    try:
        _start(ctx, "install", build)
        return _finished(ctx)
    except _REFUSALS as exc:
        raise ModelRetry(str(exc)) from None


def export_game(ctx: RunContext[ToolContext], preset: str, build: str = "") -> dict:
    """Build the game with one of its export presets ("web" for a web game) and wait for it. The
    admin is asked first. A Godot game without presets needs export_presets.cfg, added as a task.

    Args:
        preset: From game_overview's export_presets.
        build: A task's build id, to export that branch. Leave out for the game.
    """
    try:
        _start(ctx, "export", build, preset)
        return _finished(ctx)
    except _REFUSALS as exc:
        raise ModelRetry(str(exc)) from None


def game_log(ctx: RunContext[ToolContext]) -> dict:
    """What the running game, or the last run, printed, and how many errors it holds."""
    try:
        status = play.status(ctx.deps.data_dir, _project(ctx))
    except _REFUSALS as exc:
        raise ModelRetry(str(exc)) from None
    return {"run": status["run"], "errors": status["errors"], "log": status["log"][-8000:]}


def game_picture(ctx: RunContext[ToolContext]) -> list:
    """See the running game's window. Places in it are given to game_input as fractions: x from 0
    at the left to 1 at the right, y from 0 at the top to 1 at the bottom.
    """
    project = _project(ctx)
    try:
        made = play.screenshot(ctx.deps.data_dir, project)
        path = play.shot(project, made["name"])
    except _REFUSALS as exc:
        raise ModelRetry(str(exc)) from None
    return [str(path), BinaryContent(path.read_bytes(), media_type="image/png")]


class GameEvent(BaseModel):
    """One thing done to the running game."""

    type: Literal["click", "move", "key", "action", "wait"]
    x: float | None = Field(default=None, description="click, move: 0 is the left, 1 the right")
    y: float | None = Field(default=None, description="click, move: 0 is the top, 1 the bottom")
    button: Literal["left", "right"] | None = Field(default=None, description="click")
    key: str | None = Field(
        default=None, description='key: the engine\'s name for it, "Space" (Unreal: "SpaceBar")'
    )
    action: str | None = Field(default=None, description='action: Godot only, like "ui_accept"')
    seconds: float | None = Field(
        default=None, description="key, action: how long it is held; wait: how long"
    )


def game_input(ctx: RunContext[ToolContext], events: list[GameEvent]) -> list:
    """Play the running game, then see it. The events happen one after another.

    A game that asks where the mouse is (get_mouse_position and the like) gets the real cursor,
    not the click. Game code should read the event's own position, which also serves touch.
    In Unreal, a game that captures the mouse (no cursor on screen) takes later clicks itself
    instead of its UI, as it does for a player.

    Args:
        events: For example [{"type": "click", "x": 0.5, "y": 0.5}, {"type": "wait",
            "seconds": 1}, {"type": "key", "key": "Space"}].
    """
    try:
        sent = [e.model_dump(exclude_none=True) for e in events]
        play.send_input(ctx.deps.data_dir, _project(ctx), sent)
    except _REFUSALS as exc:
        raise ModelRetry(str(exc)) from None
    return game_picture(ctx)


def stop_game(ctx: RunContext[ToolContext]) -> str:
    """Stop the running game."""
    play.stop(ctx.deps.data_dir)
    return "Stopped."


GAME_TOOLS = (
    Tool(game_overview),
    Tool(read_design),
    Tool(game_log),
    Tool(game_picture),
    Tool(game_input, metadata={"proposes": True, "changes": True}),
    Tool(stop_game, metadata={"proposes": True, "changes": True}),
    *(
        Tool(f, requires_approval=True, metadata=PROPOSES)
        for f in (write_design, plan_task, update_task)
    ),
    # Not `proposes`: they run code, so only the chat's Approve card can start them.
    Tool(start_game, requires_approval=True),
    Tool(export_game, requires_approval=True),
    Tool(install_packages, requires_approval=True),
)
