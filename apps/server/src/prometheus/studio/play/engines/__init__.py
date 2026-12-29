"""One class for each engine Apollo runs: all that sets it apart is in there."""

from pathlib import Path

from prometheus.studio.pipeline import run_json
from prometheus.studio.play.engines.base import Engine
from prometheus.studio.play.engines.bevy import Bevy
from prometheus.studio.play.engines.defold import Defold
from prometheus.studio.play.engines.ebitengine import Ebitengine
from prometheus.studio.play.engines.godot import Godot
from prometheus.studio.play.engines.love import Love
from prometheus.studio.play.engines.pygame import Pygame
from prometheus.studio.play.engines.roblox import Roblox
from prometheus.studio.play.engines.unity import Unity
from prometheus.studio.play.engines.unreal import Unreal
from prometheus.studio.play.engines.web import Web
from prometheus.studio.play.model import PlayError
from prometheus.studio.projects import Project

# The first that claims a folder is its engine. Web claims any package.json, so those with a
# project file of their own come before it.
_CLAIMING = (Unity, Unreal, Defold, Roblox, Love, Bevy, Ebitengine, Web, Pygame)
_BY_ID: dict[str, type[Engine]] = {e.id: e for e in (Godot, *_CLAIMING)}


def of_project(project: Project) -> Engine:
    """The engine of the project's game, with what runs it on this machine."""
    found = run_json(project, "asset", "engine")
    engine = _BY_ID.get((found.get("engine") or {}).get("id"))
    if not engine:
        raise PlayError("Apollo can't run this engine's games yet")
    return engine.locate(found)


def detect(folder: Path) -> str | None:
    """The id of the engine a folder's files are of, or None when nothing says."""
    if (folder / "project.godot").is_file():
        return Godot.id
    return next((e.id for e in _CLAIMING if e.claims(folder)), None)


def of_folder(folder: Path) -> Engine:
    """The engine a folder's files are of, without what runs it. Godot when nothing says so."""
    return next((e() for e in _CLAIMING if e.claims(folder)), Godot())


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
    return detect(folder) == Web.id and not (folder / "node_modules").is_dir()
