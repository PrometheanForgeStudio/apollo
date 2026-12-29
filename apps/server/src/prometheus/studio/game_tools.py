"""What an agent can do with the game itself: know it, design it, plan it, run it and play it.

Running and exporting execute the game's code, so they ask the admin in the chat each time, unless
the person turned that off for the project. Playing a game that is already running does not ask.
"""

import json
import os
import subprocess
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


def _unattended(context: ToolContext) -> bool:
    return play.unattended(context.data_dir, ProjectStore(context.data_dir).active().name)


RUNS = {"preapproved": _unattended}
"""What a person can let agents do to a project without asking. Installing packages is not one:
it downloads and runs other people's scripts."""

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
    project = _project(ctx)
    try:
        if not project.folder:
            raise ModelRetry("No game folder is open: the person opens one in Settings, Projects")
        branches = builds.open_builds(ctx.deps.data_dir, project)
        stuck = builds.blocked(ctx.deps.data_dir, project)
        status = play.status(ctx.deps.data_dir, project)
        items = overview.tasks(project)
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
                    "waits_for": overview.waiting_for(t, items),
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


def edit_design(ctx: RunContext[ToolContext], page: str, old: str, new: str) -> str:
    """Change one passage of a design page, leaving the rest as it is.

    Args:
        page: The page's name, or "brief".
        old: The text to replace, exactly as the page has it, occurring once.
        new: What goes in its place.
    """
    project = _project(ctx)
    try:
        if page == "brief":
            text = design.replaced(overview.brief(project), old, new)
            overview.set_brief(project, text[:20_000])
        else:
            design.write(project, page, design.replaced(design.read(project, page), old, new))
    except _REFUSALS as exc:
        raise ModelRetry(str(exc)) from None
    _record(ctx, "studio.design.write", page)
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
        task = overview.add_task(
            _project(ctx),
            title,
            detail=detail,
            criteria=criteria,
            role=role,
            depends_on=depends_on,
            priority=priority,
            subtasks=[{"title": s} for s in subtasks or []],
        )
    except _REFUSALS as exc:
        raise ModelRetry(str(exc)) from None
    _record(ctx, "studio.task.add", task["id"])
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
    project = _project(ctx)
    try:
        if remove:
            branches = builds.open_builds(ctx.deps.data_dir, project)
            if task_id in branches:
                raise ModelRetry("That task has a branch: the person merges or discards it first")
            if not any(t.get("id") == task_id for t in overview.tasks(project)):
                raise ModelRetry("That task is gone")
            overview.remove_task(project, task_id)
        else:
            if criteria is not None and task_id in builds.open_builds(ctx.deps.data_dir, project):
                raise ModelRetry("That task has a branch: only the person changes its criteria")
            if depends_on is not None and task_id in builds.open_builds(ctx.deps.data_dir, project):
                raise ModelRetry("That task has a branch: only the person changes its dependencies")
            changed = (criteria, role, depends_on, priority, subtasks, assets)
            if title or detail or any(v is not None for v in changed):
                overview.edit_task(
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
                items = overview.tasks(project)
                task = next((t for t in items if t.get("id") == task_id), {})
                if overview.waiting_for(task, items):
                    raise ModelRetry("That task waits for others that aren't done")
            if status:
                overview.set_status(project, task_id, status)
    except _REFUSALS as exc:
        raise ModelRetry(str(exc)) from None
    _record(ctx, "studio.task.remove" if remove else "studio.task.update", task_id)
    return "Saved."


def _start(
    ctx: RunContext[ToolContext], kind: str, build: str, preset: str = "", **options: Any
) -> None:
    project = _project(ctx)
    data_dir = ctx.deps.data_dir
    if build and build in builds.blocked(data_dir, project):
        raise ModelRetry(
            f"Blocked: its tests failed {builds.MAX_FAILED_TESTS} times in a row. Stop working on "
            "it and tell the person what fails; only they can let you try again."
        )
    # The person has just approved this call, or said this project needs no asking: either is
    # their yes to the branch as it is now.
    version = builds.changes(data_dir, project, build)["version"] if build else None
    play.start(data_dir, project, kind, build or None, version, True, preset, **options)
    _record(ctx, f"studio.play.{kind}", build or project.name)


def _finished(ctx: RunContext[ToolContext]) -> dict:
    project = _project(ctx)
    while True:
        status = play.status(ctx.deps.data_dir, project)
        if not status["run"] or not status["run"]["running"]:
            return {**status["run"], "errors": status["errors"], "log": status["log"][-8000:]}
        time.sleep(0.5)


def _with_checks(ctx: RunContext[ToolContext], build: str, result: dict) -> dict:
    """A test run's result, with where the criteria it ran for now stand."""
    project = _project(ctx)
    items = overview.tasks(project)
    if build:
        task_id = builds.get(ctx.deps.data_dir, project, build)["task_id"]
        items = [t for t in items if t.get("id") == task_id]
    found = play.task_checks(ctx.deps.data_dir, project, items)
    checks = [c for states in found.values() for c in states]
    return {**result, "checks": checks} if checks else result


def start_game(
    ctx: RunContext[ToolContext],
    kind: Literal["game", "tests", "build"] = "game",
    build: str = "",
    fresh: bool = False,
    seed: int | None = None,
    preset: str = "",
) -> Any:
    """Run the game, an exported build of it, or its tests (Godot: tests/run_tests.gd; web: npm
    test) and wait for the tests. The admin is asked first: it runs the game's code. Then use
    game_picture, game_input and game_log, and stop_game when done. Saves made by runs from Apollo
    are kept apart from the person's own.

    Run a task's tests with this tool, not by running the engine yourself: only a run made here is
    recorded against the branch and its criteria.

    A test says whether an acceptance criterion holds by printing "APOLLO-CHECK <key> ok" or
    "APOLLO-CHECK <key> fail", with the criterion's key from game_overview's checks. Print ok only
    after asserting what the criterion states. The tests' result lists each criterion as passed,
    failed or unchecked; an unchecked one is not met, whatever else passed.

    The last check of a change is the build people get. After export_game, run it with kind
    "build" and its preset, play it with game_picture and game_input, then stop_game: that says
    whether it passed (it drew, printed no error and didn't crash).

    Args:
        kind: game, tests or build.
        build: A task's build id from game_overview, to run that branch. Leave out for the game.
        fresh: Start as a new player: forget what earlier runs from Apollo saved.
        seed: Godot: the same seed repeats the global random numbers, unless the game calls
            randomize() or uses its own generator.
        preset: For kind build: the export preset that export_game built, on the same branch.
    """
    try:
        _start(ctx, kind, build, preset, fresh=fresh, seed=seed)
        if kind == "tests":
            return _with_checks(ctx, build, _finished(ctx))
    except _REFUSALS as exc:
        raise ModelRetry(str(exc)) from None
    return "Started. Give it a few seconds, then look with game_picture."


def run_editor_script(ctx: RunContext[ToolContext], script: str, build: str) -> dict:
    """Run a script in the engine's editor, without a window, on a task's branch, and wait: to
    make or change scenes, nodes, levels, actors, prefabs and settings with the engine's own API
    instead of editing its files by hand, or to print what they hold. The admin is asked first.
    A Godot script on macOS has no network and writes only to the branch and the game's saves.
    Print what you did; then check `git diff`.

    Godot: GDScript that `extends SceneTree`, works in `_initialize()` and ends with `quit(0)`;
    save scenes with PackedScene.pack and ResourceSaver.save to res:// paths. Unreal: Python using
    the `unreal` module. Unity: C# with `public static class ApolloScript { public static void
    Run() }`, using UnityEditor.

    Args:
        script: The whole script.
        build: The task's build id from game_overview.
    """
    try:
        _start(ctx, "script", build, script=script)
        return _finished(ctx)
    except _REFUSALS as exc:
        raise ModelRetry(str(exc)) from None


def simulate_game(ctx: RunContext[ToolContext], runs: int = 100, build: str = "") -> dict:
    """Let the game play itself many times without a window, to balance it, and wait. The admin is
    asked first: it runs the game's code. The game says how: tests/simulate.gd (Godot, a SceneTree
    script) or a "simulate" npm script, which reads the APOLLO_SIM_RUNS variable and prints the
    results, such as win rate, length and what ended each run.

    Args:
        runs: How many games to play, 1 to 100000.
        build: A task's build id, to simulate that branch. Leave out for the game.
    """
    try:
        _start(ctx, "simulate", build, runs=min(max(runs, 1), 100_000))
        return _finished(ctx)
    except _REFUSALS as exc:
        raise ModelRetry(str(exc)) from None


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
    seen = [str(path), BinaryContent(path.read_bytes(), media_type="image/png")]
    # Godot also says what it played since the last picture and how fast it runs.
    return [*seen, json.dumps(made["heard"])] if made.get("heard") else seen


def game_watch(ctx: RunContext[ToolContext], seconds: float = 2, frames: int = 4) -> list:
    """Watch the running game move: several pictures spread over some seconds, oldest first. For
    animation, effects and timing that one picture can't show.

    Args:
        seconds: How long to watch, 0.5 to 20.
        frames: How many pictures, 2 to 8.
    """
    seconds, frames = min(max(seconds, 0.5), 20), min(max(frames, 2), 8)
    seen: list = []
    began = time.monotonic()
    for index in range(frames):
        time.sleep(max(0, began + seconds * index / (frames - 1) - time.monotonic()))
        # When each was taken: a picture itself takes a moment.
        seen.append(f"At {time.monotonic() - began:.1f} s:")
        seen += game_picture(ctx)[1:]
    return seen


class GameEvent(BaseModel):
    """One thing done to the running game."""

    type: Literal["click", "move", "key", "action", "wait", "speed"]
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
    scale: float | None = Field(
        default=None,
        description="speed: 0 pauses the game, 1 is normal, up to 4; not for web games",
    )


def game_input(ctx: RunContext[ToolContext], events: list[GameEvent]) -> list:
    """Play the running game, then see it. The events happen one after another.

    To check timing, end with {"type": "speed", "scale": 0}: the game stays paused while you
    look; set scale 1 first in the next call.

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


def stop_game(ctx: RunContext[ToolContext]) -> Any:
    """Stop the running game. For an exported build, this also says whether it passed."""
    project = _project(ctx)
    run = play.status(ctx.deps.data_dir, project)["run"]
    play.stop(ctx.deps.data_dir)
    if run and run["kind"] == "build":
        return _finished(ctx)
    return "Stopped."


GAME_TOOLS = (
    Tool(game_overview),
    Tool(read_design),
    Tool(game_log),
    Tool(game_picture),
    Tool(game_watch),
    Tool(game_input, metadata={"proposes": True, "changes": True}),
    Tool(stop_game, metadata={"proposes": True, "changes": True}),
    *(
        Tool(f, requires_approval=True, metadata=PROPOSES)
        for f in (write_design, edit_design, plan_task, update_task)
    ),
    # Not `proposes`: they run code, so only the chat's Approve card can start them.
    Tool(start_game, requires_approval=True, metadata=RUNS),
    Tool(simulate_game, requires_approval=True, metadata=RUNS),
    Tool(run_editor_script, requires_approval=True, metadata=RUNS),
    Tool(export_game, requires_approval=True, metadata=RUNS),
    Tool(install_packages, requires_approval=True),
)
