"""Every model, tool and dependency Apollo can use: whether it is here, what it costs, and how to
get or remove it. Behind the studio's Downloads tab and `python -m tools component`.

Nothing here runs by itself. An install names its size, source and licence first, downloads only
after consent, and uses pinned revisions. Only what Apollo itself downloaded can be removed:
caches shared with other programs, the AI Python environment and programs installed on the system
are left alone. System programs are installed by the machine's own package manager.

A model's folder describes its rows and holds their `Recipe`s (how to install and remove them) in
`component.py`, each row with its place on the tab; adding the folder is enough.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from importlib import import_module
from importlib.util import find_spec
from pathlib import Path
from pkgutil import iter_modules

from hephaestus import app_plugins, optin, profile
from hephaestus.components import system
from hephaestus.components.model import Component, Recipe
from hephaestus.components.python_env import PYTHON, missing_python
from hephaestus.storage import FileLock

__all__ = ["HEADROOM_GB", "PYTHON", "Component", "Recipe", "catalog", "command", "get", "install", "missing_python",
           "recipes", "remove", "warnings"]

HEADROOM_GB = 2      # free space kept beyond a download


def _listing() -> list:
    """Every module with `ROWS`: the engine's own, and those of the app's component packages. A folder
    in one of them (a model) lists its rows in its `component` module."""
    found = []
    for package in ("hephaestus.components", *profile.current().component_packages):
        for info in iter_modules(import_module(package).__path__):
            name = f"{package}.{info.name}"
            if info.ispkg:
                name += ".component"
                if find_spec(name) is None:
                    continue
            elif package.endswith(".models"):
                continue        # a script the folders share
            module = import_module(name)
            if hasattr(module, "ROWS"):
                found.append(module)
    return found + app_plugins.listing()


def recipes() -> dict[str, Recipe]:
    return {cid: recipe for module in _listing() for cid, recipe in getattr(module, "RECIPES", {}).items()}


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
    rows = sorted((row for module in _listing() for row in module.ROWS), key=lambda row: row[0])
    listed = []
    for _, make in rows:
        made = make()
        listed += made if isinstance(made, list) else [made]
    return [*listed, *_warned(listed)]


def get(component_id: str) -> Component:
    for c in catalog():
        if c.id == component_id:
            return c
    raise KeyError(f"no component {component_id!r}")


def _recipe(c: Component) -> Recipe:
    return recipes().get(c.id, system.SYSTEM)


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
    with FileLock(profile.home() / "engines" / ".install.lock"):
        # No input: a password or licence prompt fails and shows in the log instead of hanging.
        subprocess.run(command(c), check=True, env=env, stdin=subprocess.DEVNULL,
                       cwd=profile.current().launch_folder)  # `python -m tools...`
    return get(component_id)


def remove(component_id: str) -> Component:
    """Delete what Apollo downloaded for a component. Files it shares with another stay with that one."""
    c = get(component_id)
    recipe = _recipe(c)
    if not c.removable or not recipe.remove:
        raise RuntimeError(f"Apollo does not remove {c.name}: {c.hint or 'it was not installed by Apollo'}")
    recipe.remove(c, Path(c.location).resolve())
    return get(component_id)
