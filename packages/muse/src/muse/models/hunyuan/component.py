"""Hunyuan3D on the Downloads tab."""

from __future__ import annotations

import shutil
from pathlib import Path

from hephaestus import optin
from hephaestus.components.model import Component, Recipe, setup_module, used
from muse.models.hunyuan import install as hunyuan_setup


def hunyuan() -> Component:
    agreed = optin.accepted("hunyuan3d")
    left = hunyuan_setup.missing()
    folder = hunyuan_setup.engine_dir()
    return Component("hunyuan3d", "Hunyuan3D 2.0", "model", "another image-to-3D model, not for the EU, UK or South Korea",
                     "Tencent Hunyuan Community License", optin.HUNYUAN3D.licence_url, hunyuan_setup.download_gb(),
                     not left and bool(agreed), str(folder), used(folder), ["python-packages"],
                     ", ".join(left), installable=bool(agreed) and bool(left), removable=folder.is_dir(),
                     hint="" if agreed else "Off. Agree to the licence before installing.",
                     terms=optin.HUNYUAN3D.terms, agreed=agreed["country"] if agreed else "")


def _remove_hunyuan(c: Component, folder: Path) -> None:
    if folder != hunyuan_setup.engine_dir().resolve() or not (folder / "source" / ".git").is_dir():
        raise RuntimeError(f"{folder} is not a Hunyuan3D folder Apollo made: not removed")
    shutil.rmtree(folder)


# (place on the Downloads tab, what makes the row or rows)
ROWS = ((200, hunyuan),)
RECIPES = {"hunyuan3d": Recipe(setup_module("hunyuan_setup"), _remove_hunyuan)}
