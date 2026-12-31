"""Every model, tool and dependency Apollo can use: whether it is here, what it costs, and how to
get or remove it. Behind the studio's Downloads tab and `python -m tools component`.

Nothing here runs by itself. An install names its size, source and licence first, downloads only
after consent, and uses pinned revisions. Only what Apollo itself downloaded can be removed:
caches shared with other programs, the AI Python environment and programs installed on the system
are left alone. System programs are installed by the machine's own package manager.

Each family of components is a module of this package: it describes its rows and holds their
`Recipe`s (how to install and remove them). A new component is a row and a recipe in its family, and
its line in `catalog`.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

from hephaestus import optin
from muse import pixal3d_setup as pixal
from muse.components import audio, models_3d, models_direct3d, motion, pictures, tools
from hephaestus.components import python_env
from hephaestus.components.model import Component, Recipe
from hephaestus.components.python_env import PYTHON, missing_python
from hephaestus.storage import FileLock

__all__ = ["HEADROOM_GB", "PYTHON", "Component", "Recipe", "catalog", "command", "get", "install", "missing_python",
           "remove", "warnings"]

HEADROOM_GB = 2      # free space kept beyond a download
RECIPES = {cid: recipe for family in (models_3d, models_direct3d, pictures, audio, motion, tools, python_env)
           for cid, recipe in family.RECIPES.items()}


def warnings() -> dict:
    """Every licence warning there is to approve: the listed ones, and any provider with limited rights."""
    from hephaestus.providers import approval_needed, default_registry

    found = dict(optin.OPT_INS)
    for provider in default_registry().all():
        needed = approval_needed(provider)
        if needed:
            found.setdefault(needed.id, needed)
    return found


def _warned(listed: list[Component]) -> list[Component]:
    """Rows for warnings no other component carries, so they can be approved on the same page."""
    have = {c.id for c in listed}
    out = []
    for oid, warning in warnings().items():
        if oid in have or oid in optin.OPT_INS:
            continue
        agreed = optin.accepted(oid)
        out.append(Component(oid, warning.name, "model", "needs your approval before it runs", "limited rights",
                             warning.licence_url, installed=bool(agreed), terms=warning.terms,
                             agreed=agreed["country"] if agreed else ""))
    return out


def catalog() -> list[Component]:
    listed = [*models_3d.engine_models(), models_3d.hunyuan(), models_3d.sf3d(), *models_direct3d.rows(), *pictures.hub_models(), *pictures.add_ons(),
              *pictures.sdcpp(), pictures.qwen(), audio.ace_step(), audio.moss_sfx(), audio.speech(), audio.voice_changer(), pictures.esrgan(), pictures.marigold(), pictures.layers(), pictures.video(), pictures.faces(), pictures.lipsync(),
              motion.skintokens(), *tools.system_tools(), tools.gltfpack_tool(), tools.validator(),
              tools.usdz_checker(), tools.pdf_reader(), tools.vision(), tools.kimodo(), tools.claude_chat(), motion.unimate(), python_env.python_env(),
              python_env.python_packages()]
    return [*listed, *_warned(listed)]


def get(component_id: str) -> Component:
    for c in catalog():
        if c.id == component_id:
            return c
    raise KeyError(f"no component {component_id!r}")


def _recipe(c: Component) -> Recipe:
    return RECIPES.get(c.id, tools.SYSTEM)


def command(c: Component) -> list[str]:
    """The argv that installs `c`; its output is the progress log."""
    return _recipe(c).command(c)


def install(component_id: str) -> Component:
    c = get(component_id)
    if not c.installable:
        if c.installed:
            return c
        raise RuntimeError(f"Apollo does not install {c.name}: {c.hint or c.source}")
    for need in c.needs:
        if not get(need).installed:
            raise RuntimeError(f"install {get(need).name} first")
    if c.size_gb:
        base = Path(c.location)
        while not base.exists():
            base = base.parent
        free = shutil.disk_usage(base).free / 1e9
        if not c.installed and free < c.size_gb + HEADROOM_GB:
            raise RuntimeError(f"{c.name} needs {c.size_gb:g} GB and {free:.0f} GB is free")
    env = os.environ.copy()
    env["HOMEBREW_NO_INSTALLED_DEPENDENTS_CHECK"] = "1"     # brew must not upgrade other programs
    adjust = _recipe(c).env
    if adjust:
        adjust(env, lambda other: get(other).location)
    # One install at a time: two would write the same files and build the same engine.
    with FileLock(pixal.engine_dir().parent / ".install.lock"):
        # No input: a password or licence prompt fails and shows in the log instead of hanging.
        subprocess.run(command(c), check=True, env=env, stdin=subprocess.DEVNULL,
                       cwd=Path(__file__).resolve().parents[4] / "pipeline")  # `python -m tools...`
    return get(component_id)


def remove(component_id: str) -> Component:
    """Delete what Apollo downloaded for a component. Files it shares with another stay with that one."""
    c = get(component_id)
    recipe = _recipe(c)
    if not c.removable or not recipe.remove:
        raise RuntimeError(f"Apollo does not remove {c.name}: {c.hint or 'it was not installed by Apollo'}")
    recipe.remove(c, Path(c.location).resolve())
    return get(component_id)
