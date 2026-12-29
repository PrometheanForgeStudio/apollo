"""One class for each engine Apollo runs: all that sets it apart is in there."""

from pathlib import Path

from prometheus.studio.pipeline import run_json
from prometheus.studio.play.engines.base import Engine
from prometheus.studio.play.engines.godot import Godot
from prometheus.studio.play.engines.unity import Unity
from prometheus.studio.play.engines.unreal import Unreal
from prometheus.studio.play.engines.web import Web
from prometheus.studio.play.model import PlayError
from prometheus.studio.projects import Project

_BY_ID: dict[str, type[Engine]] = {e.id: e for e in (Godot, Web, Unreal, Unity)}


def of_project(project: Project) -> Engine:
    """The engine of the project's game, with what runs it on this machine."""
    found = run_json(project, "asset", "engine")
    engine = _BY_ID.get((found.get("engine") or {}).get("id"))
    if not engine:
        raise PlayError("Apollo can't run this engine's games yet")
    return engine.locate(found)


def of_folder(folder: Path) -> Engine:
    """The engine a folder's files are of, without what runs it. Godot when nothing says so."""
    return next((e() for e in (Unity, Unreal, Web) if e.claims(folder)), Godot())


def has_tests(folder: Path) -> bool:
    return of_folder(folder).has_tests(folder)


def has_simulation(folder: Path) -> bool:
    """Whether the game can play itself many times over, for balancing."""
    return of_folder(folder).has_simulation(folder)


def presets(folder: Path) -> list[dict]:
    """The export presets the game already has. Apollo keeps no list of platforms of its own.
    A web game has one: its build script. An Unreal game is packaged for this machine."""
    return of_folder(folder).presets(folder)


def needs_install(folder: Path) -> bool:
    return Web.claims(folder) and not (folder / "node_modules").is_dir()
