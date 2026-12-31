"""Game-engine support. See docs/ARCHITECTURE.md §6 and docs/PIPELINES.md.

An engine is a first-class target for a pipeline: it declares which import check
it runs (if any), how a package is laid out and how the asset is exported. The
pipeline engine never hard-codes Godot; it asks the engine registry, so adding
a new engine (Unreal, a custom GLB target, ...) is pure data plus an optional
verdict function.

Code here only imports stdlib and the studio core. The engine binaries
themselves (Godot, the Unreal editor) are external providers, detected like any
other provider; an engine whose import-check provider is missing is simply
skipped (recorded as skipped), never a hard failure.
"""

from __future__ import annotations

import json
import os
import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from hephaestus import locate
from hephaestus.pipeline import RunState, Stage
from hephaestus.providers import StageContext, StageOutput
from hephaestus.storage import now


@dataclass
class Engine:
    """One export target.

    id          stable kebab-case id used in asset records and URLs
    name        human name
    import_capability  capability whose provider performs the headless import
                            check (None: no engine check, e.g. "generic")
    verdict     builtin stage function that turns the provider's import report
                into a validation report (None when there is no import check)
    optional    when True, a missing import-check provider is recorded as
                skipped instead of failing the plan
    """

    id: str
    name: str
    import_capability: str | None = None
    verdict: Callable[[RunState, StageContext], StageOutput] | None = None
    optional: bool = True


def godot_engine() -> Engine:
    from apollo_games.pipelines.steps.engine_verdicts import godot_verdict

    return Engine(
        id="godot",
        name="Godot 4",
        import_capability="engine.import-check.godot",
        verdict=godot_verdict,
    )


def unreal_engine() -> Engine:
    from apollo_games.pipelines.steps.engine_verdicts import unreal_verdict

    return Engine(
        id="unreal",
        name="Unreal Engine 5",
        import_capability="engine.import-check.unreal",
        verdict=unreal_verdict,
    )


def unity_engine() -> Engine:
    from apollo_games.pipelines.steps.engine_verdicts import unity_verdict

    return Engine(
        id="unity",
        name="Unity 6",
        import_capability="engine.import-check.unity",
        verdict=unity_verdict,
    )


def generic_engine() -> Engine:
    """Plain GLB export: no engine import check, just package with a manifest."""
    return Engine(id="generic", name="Generic GLB", import_capability=None, verdict=None)


# Built lazily on first use so `pipelines` can import this module without
# pulling in its own verdict functions (which live in `pipelines`).
_ALL: dict[str, Engine] | None = None


def _build() -> dict[str, Engine]:
    return {
        "godot": godot_engine(),
        "unreal": unreal_engine(),
        "unity": unity_engine(),
        "generic": generic_engine(),
    }


def get(engine_id: str) -> Engine:
    global _ALL
    if _ALL is None:
        _ALL = _build()
    try:
        return _ALL[engine_id]
    except KeyError:
        raise KeyError(f"no engine {engine_id!r}; known: {', '.join(sorted(_ALL))}") from None


PROGRAMS = {
    # engine id: what `locate.find` takes to find the program that runs its games
    "bevy": ("cargo", "APOLLO_CARGO"),
    "defold": ("bob", "APOLLO_BOB"),
    "ebitengine": ("go", "APOLLO_GO"),
    "love": ("love", "APOLLO_LOVE"),
    "pygame": ("python3", "APOLLO_GAME_PYTHON", ("python",)),
    "roblox": ("rojo", "APOLLO_ROJO"),
}


def program(engine_id: str) -> str | None:
    """The program that runs the games of an engine in `PROGRAMS`, or None."""
    name, env_var, *aliases = PROGRAMS[engine_id]
    if engine_id != "pygame" or os.environ.get(env_var):
        return locate.find(name, env_var, *aliases)
    # A virtual environment on the PATH is Apollo's, or whoever started it: never the game's.
    path = os.pathsep.join(
        d for d in os.environ.get("PATH", "").split(os.pathsep) if d and not (Path(d).parent / "pyvenv.cfg").is_file()
    )
    return next(filter(None, (shutil.which(n, path=path) for n in (name, *aliases[0]))), None)


# --- which engine a game folder is for ---------------------------------------

def _text(path: Path) -> str:
    try:
        return path.read_text("utf-8-sig")
    except (OSError, UnicodeDecodeError):
        return ""


def _json(path: Path) -> dict:
    try:
        data = json.loads(_text(path))
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def _found(engine_id: str, version: object = None) -> dict:
    return {"id": engine_id, "version": str(version) if version else None}


def detect(folder: Path) -> dict | None:
    """The engine of the game in `folder`, read from the engine's own project file.

    `{"id": ..., "version": str | None}` with godot, unreal, unity, threejs (any web game), bevy,
    defold, ebitengine, love, pygame or roblox, or None when the folder's top level has no project
    file Apollo knows.
    """
    if (folder / "project.godot").is_file():
        features = re.search(r'^config/features=PackedStringArray\((.*)\)',
                             _text(folder / "project.godot"), re.MULTILINE)
        version = features and re.search(r'"(\d+\.\d+)"', features.group(1))
        return _found("godot", version and version.group(1))
    uprojects = sorted(folder.glob("*.uproject"))
    if uprojects:
        version = str(_json(uprojects[0]).get("EngineAssociation") or "")
        # A source build is named by a GUID, which says nothing about the version.
        return _found("unreal", None if version.startswith("{") else version)
    unity = folder / "ProjectSettings" / "ProjectVersion.txt"
    if unity.is_file():
        version = re.search(r"^m_EditorVersion:\s*(\S+)", _text(unity), re.MULTILINE)
        return _found("unity", version and version.group(1))
    if (folder / "game.project").is_file():
        return _found("defold")
    if (folder / "default.project.json").is_file():
        return _found("roblox")
    if (folder / "main.lua").is_file():
        version = re.search(r'\.version\s*=\s*"([\d.]+)"', _text(folder / "conf.lua"))
        return _found("love", version and version.group(1))
    cargo = _text(folder / "Cargo.toml")
    if re.search(r"^\s*(bevy\s*=|\[[^\]]*dependencies\.bevy\])", cargo, re.MULTILINE):
        version = re.search(r'^\s*bevy\s*=.*?"(\d[\d.]*)"', cargo, re.MULTILINE)
        return _found("bevy", version and version.group(1))
    gomod = _text(folder / "go.mod")
    if "github.com/hajimehoshi/ebiten" in gomod:
        version = re.search(r"github\.com/hajimehoshi/ebiten\S*\s+v([\d.]+)", gomod)
        return _found("ebitengine", version and version.group(1))
    package = _json(folder / "package.json")
    for key in ("dependencies", "devDependencies"):
        wanted = package.get(key)
        for library in ("three", "phaser", "pixi.js"):
            if isinstance(wanted, dict) and library in wanted:
                return _found("threejs", wanted[library])
    if any("pygame" in _text(folder / f).lower() for f in ("requirements.txt", "pyproject.toml")):
        return _found("pygame")
    return None


# --- engine tail stages: import check -> verdict -> package ------------------

def engine_tail_stages(
    engine: Engine,
    params: dict,
    mesh_ref: str,
    *,
    timeout_s: float | None = None,
    engine_marks: str | None = None,
    package_marks: str = "exported",
    approval_before_package: bool = False,
    extras: dict[str, str] | None = None,
) -> list[Stage]:
    """The shared tail of every pipeline: (optional) engine import check,
    (`extras` are the levels of detail and web copies to pack with the mesh),
    (optional) engine verdict, then package for this engine.

    `mesh_ref` is the "<stage>:<artifact>" of the mesh to check and package,
    e.g. "process:mesh" or "rig:mesh".

    `engine_marks` is the level mark for the engine check stage
    (e.g. "engine-verified"); `package_marks` is the mark for the package
    stage (default "exported").

    When the engine has no import check ("generic"), the tail is just the
    package stage. When the import-check provider is not installed, the
    import and verdict stages are skipped (optional), so the asset can still
    be packaged and exported.
    """
    stages: list[Stage] = []
    if engine.import_capability and engine.verdict:
        stages.append(
            Stage(
                "engine-import",
                capability=engine.import_capability,
                provider=f"{engine.id}-import",
                title=f"Import into {engine.name}",
                inputs={"mesh": mesh_ref},
                optional=True,
                timeout_s=timeout_s or 900,
            )
        )
        stages.append(
            Stage(
                "engine-check",
                builtin=engine.verdict,
                title=f"Check the {engine.name} import",
                marks=engine_marks,
                inputs={
                    "engine": "engine-import:report",
                    "mesh": mesh_ref,
                },
                optional=True,
            )
        )
    stages.append(
        Stage(
            "package",
            builtin=_package_for(engine),
            title=f"Package for {engine.name}",
            params={"main": mesh_ref},
            inputs=dict(extras or {}),
            marks=package_marks,
            approval="before" if approval_before_package else None,
        )
    )
    return stages


def _package_for(engine: Engine) -> Callable[[RunState, StageContext], StageOutput]:
    """Wrap the shared `package_model` so it records the engine and target."""

    def _package_engine(state: RunState, ctx: StageContext) -> StageOutput:
        from muse.pipelines.steps.package import package_model

        ctx.params["engine"] = engine.id
        return package_model(state, ctx)

    return _package_engine
