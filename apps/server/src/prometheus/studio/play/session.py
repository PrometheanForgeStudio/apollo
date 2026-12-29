"""The one run this server holds: starting it, stopping it and saying how it stands."""

import shutil
import threading
from pathlib import Path

from prometheus.studio import builds
from prometheus.studio.play import engines, exports, sandbox
from prometheus.studio.play.consent import unattended
from prometheus.studio.play.drive import drive, kill
from prometheus.studio.play.engines.godot import SIMULATION
from prometheus.studio.play.logs import ERROR, shown
from prometheus.studio.play.model import PlayError, Run, lock, shots_folder
from prometheus.studio.projects import Project

MAX_SCRIPT = 100_000

_runs: dict[Path, Run] = {}


def program(project: Project) -> str | None:
    """The program that runs this game."""
    return engines.of_project(project).program


def _target(data_dir: Path, project: Project, build_id: str | None) -> Path:
    if not project.folder or not project.folder.is_dir():
        raise PlayError("Open a folder first")
    if not build_id:
        return project.folder
    build = builds.get(data_dir, project, build_id)
    copy = Path(build["worktree"])
    if build["status"] != "open" or not copy.is_dir():
        raise PlayError("That branch is closed")
    return copy


def start(
    data_dir: Path,
    project: Project,
    kind: str,
    build_id: str | None,
    confirm: str | None,
    person: bool,
    preset: str = "",
    fresh: bool = False,
    seed: int | None = None,
    runs: int = 0,
    script: str = "",
) -> str | None:
    """Start the game, an exported build of it, its tests, a simulation, an editor script or an
    export. `fresh` forgets
    the saves of earlier runs; `seed` makes Godot's global random numbers repeat; `runs` is what
    a simulation is asked to play. For a branch that hasn't been run as it is now, returns the
    version a person has to confirm instead: it holds code an agent wrote."""
    engine = engines.of_project(project)
    folder = _target(data_dir, project, build_id)
    if not engine.ready():
        raise PlayError(engine.missing)
    if kind == "game" and not engine.live:
        raise PlayError("Apollo can't show or play this engine's games yet: test or export it")
    if kind == "install" and not engine.installs:
        raise PlayError("Only web games have packages to install")
    if kind == "tests" and not engines.has_tests(folder):
        raise PlayError("The game has no tests")
    if kind == "simulate" and not engines.has_simulation(folder):
        raise PlayError(f'The game has no simulation: {SIMULATION}, or a "simulate" npm script')
    if kind == "script":
        # What the script changes is the game's code: it goes on a branch a person reviews.
        if not build_id:
            raise PlayError("An editor script changes the game: run it on a task's branch")
        if not engine.script_suffix:
            raise PlayError("This engine has no editor to script: change the game's files")
        if not 0 < len(script) <= MAX_SCRIPT:
            raise PlayError(f"Give a script of at most {MAX_SCRIPT} characters")
        engine.check_script(folder)
    if kind == "build" and not engine.plays_builds:
        raise PlayError("Apollo plays the builds of Godot and web games only")
    if kind != "install" and engines.needs_install(folder):
        raise PlayError("Install the game's packages first")
    output = None
    if kind == "export":
        output = exports.output(data_dir, project, folder, preset, build_id)
    exported = None
    if kind == "build":
        exported = exports.finished(data_dir, project, folder, preset, build_id, engine)
    if build_id:
        version = builds.changes(data_dir, project, build_id)["version"]
        if builds.get(data_dir, project, build_id).get("run_version") != version:
            if confirm != version or not person:
                return version
            builds.ran(data_dir, project, build_id, version)
    work = data_dir / "studio" / "play"
    # What a sandboxed game may write, apart from the log and the results.
    io = work / "io"
    io.mkdir(parents=True, exist_ok=True)
    with lock:
        current = _runs.get(data_dir)
        if current and not current.done:
            raise PlayError("Stop what is running first")
        run = Run(kind, project.name, build_id, work / "log.txt", io / "shot-request", io / "input")
        run.preset, run.output = preset, output
        run.folder = folder
        if kind == "script":
            engine.place_script(run, work)
            run.script.write_text(script, "utf-8")
        run.saves = data_dir / "studio" / "saves" / project.name
        if fresh:
            shutil.rmtree(run.saves, ignore_errors=True)
        run.saves.mkdir(parents=True, exist_ok=True)
        if exported:
            export, run.code = exported
            engine.load_build(run, export, work)
        if seed is not None:
            run.env["APOLLO_SEED"] = str(seed)
        if fresh:
            run.env["APOLLO_FRESH"] = "1"
        if runs:
            run.env["APOLLO_SIM_RUNS"] = str(runs)
        run.strict = engine.strict or kind == "script"
        if output:
            # An older export must not pass for this one.
            shutil.rmtree(output.parent, ignore_errors=True)
            exports.marker(output).unlink(missing_ok=True)
            output.parent.mkdir(parents=True)
        run.log.write_bytes(b"")
        engine.clean(run)
        run.request.unlink(missing_ok=True)
        run.inputs.unlink(missing_ok=True)
        run.request.with_name("first.png").unlink(missing_ok=True)
        _runs[data_dir] = run
    own_saves = engine.keeps_saves_apart and kind != "export"
    steps = engine.steps(run, folder, data_dir)
    sandboxed = sandbox.wrap(run, steps, data_dir, engine, shots_folder(project))
    if sandboxed:
        note = "Apollo runs this sandboxed: no network, writes only to the game and this run.\n"
        run.log.write_text(note, "utf-8")
    thread = threading.Thread(target=drive, args=(run, engine, sandboxed or steps, own_saves))
    thread.daemon = True
    thread.start()
    return None


def stop(data_dir: Path) -> None:
    with lock:
        run = _runs.get(data_dir)
        if not run or run.done:
            return
        run.stopped.set()
        if run.process:
            kill(run.process)


def status(data_dir: Path, project: Project) -> dict:
    run = _runs.get(data_dir)
    tests = bool(project.folder and engines.has_tests(project.folder))
    if not run or run.project != project.name:
        busy = bool(run and not run.done)
        return {
            "run": None,
            "log": "",
            "errors": 0,
            "busy": busy,
            "has_tests": tests,
            "has_simulation": bool(project.folder and engines.has_simulation(project.folder)),
            "unattended": unattended(data_dir, project.name),
            "presets": engines.presets(project.folder) if project.folder else [],
            "needs_install": bool(project.folder and engines.needs_install(project.folder)),
        }
    text = shown(run)
    folder = project.folder
    # A merged or discarded branch has no copy left: then the game is what there is.
    if run.build:
        copy = Path(builds.get(data_dir, project, run.build)["worktree"])
        if copy.is_dir():
            folder, tests = copy, engines.has_tests(copy)
    made = run.done and run.exit_code == 0 and run.output
    return {
        "run": {
            "kind": run.kind,
            "build": run.build,
            "running": not run.done,
            "exit_code": run.exit_code,
            "output": str(made) if made else None,
            "code": run.code,
        },
        "log": text,
        "errors": len(ERROR.findall(text)),
        "busy": not run.done,
        "has_tests": tests,
        "has_simulation": bool(folder and engines.has_simulation(folder)),
        "unattended": unattended(data_dir, project.name),
        "presets": engines.presets(folder) if folder else [],
        "needs_install": bool(folder and engines.needs_install(folder)),
    }


def game(data_dir: Path, project: Project) -> Run:
    """The game that is running now, to play."""
    run = _runs.get(data_dir)
    if not run or run.done or run.kind not in ("game", "build") or run.project != project.name:
        raise PlayError("Run the game first")
    return run
