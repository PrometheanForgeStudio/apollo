"""Running the game and playing it: the run's tools, and what an agent sees and presses."""

import json
import time
from typing import Any, Literal

from pydantic import BaseModel, Field
from pydantic_ai import BinaryContent, ModelRetry, RunContext

from muse_studio import task_list
from muse_studio.projects import ProjectStore
from prometheus.studio import builds, play
from prometheus.studio.agent_context import active_project, audit_call
from prometheus.studio.game_tools.board import REFUSALS
from prometheus.tooling import ToolContext


def _unattended(context: ToolContext) -> bool:
    return play.unattended(context.data_dir, ProjectStore(context.data_dir).active().name)


RUNS = {"preapproved": _unattended}
"""What a person can let agents do to a project without asking. Installing packages is not one:
it downloads and runs other people's scripts."""


def _start(
    ctx: RunContext[ToolContext], kind: str, build: str, preset: str = "", **options: Any
) -> None:
    project = active_project(ctx)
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
    audit_call(ctx, f"studio.play.{kind}", build or project.name)


def _finished(ctx: RunContext[ToolContext]) -> dict:
    project = active_project(ctx)
    while True:
        status = play.status(ctx.deps.data_dir, project)
        if not status["run"] or not status["run"]["running"]:
            return {**status["run"], "errors": status["errors"], "log": status["log"][-8000:]}
        time.sleep(0.5)


def _with_checks(ctx: RunContext[ToolContext], build: str, result: dict) -> dict:
    """A test run's result, with where the criteria it ran for now stand."""
    project = active_project(ctx)
    items = task_list.tasks(project)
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

    Bevy, Defold, Ebitengine, LÖVE, pygame and Roblox games can't be shown or played: use kind
    "tests" (cargo test, go test, unittest in tests/, LÖVE's tests/run_tests.lua; Defold and
    Roblox have none) or export_game.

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
    except REFUSALS as exc:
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
    except REFUSALS as exc:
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
    except REFUSALS as exc:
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
    except REFUSALS as exc:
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
    except REFUSALS as exc:
        raise ModelRetry(str(exc)) from None


def game_log(ctx: RunContext[ToolContext]) -> dict:
    """What the running game, or the last run, printed, and how many errors it holds."""
    try:
        status = play.status(ctx.deps.data_dir, active_project(ctx))
    except REFUSALS as exc:
        raise ModelRetry(str(exc)) from None
    return {"run": status["run"], "errors": status["errors"], "log": status["log"][-8000:]}


def game_picture(ctx: RunContext[ToolContext]) -> list:
    """See the running game's window. Places in it are given to game_input as fractions: x from 0
    at the left to 1 at the right, y from 0 at the top to 1 at the bottom.
    """
    project = active_project(ctx)
    try:
        made = play.screenshot(ctx.deps.data_dir, project)
        path = play.shot(project, made["name"])
    except REFUSALS as exc:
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
        play.send_input(ctx.deps.data_dir, active_project(ctx), sent)
    except REFUSALS as exc:
        raise ModelRetry(str(exc)) from None
    return game_picture(ctx)


def stop_game(ctx: RunContext[ToolContext]) -> Any:
    """Stop the running game. For an exported build, this also says whether it passed."""
    project = active_project(ctx)
    run = play.status(ctx.deps.data_dir, project)["run"]
    play.stop(ctx.deps.data_dir)
    if run and run["kind"] == "build":
        return _finished(ctx)
    return "Stopped."
