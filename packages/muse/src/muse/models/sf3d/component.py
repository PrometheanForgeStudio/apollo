"""Stable Fast 3D on the Downloads tab."""

from __future__ import annotations

import shutil
from pathlib import Path

from hephaestus import optin
from hephaestus.components.model import Component, Recipe, setup_module, used
from muse.models.sf3d import install as sf3d_setup


def sf3d() -> Component:
    """Listed everywhere, so its warning can be approved; installed only where Apollo can set it up."""
    supported = sf3d_setup.platform_name() is not None
    agreed = optin.accepted("sf3d")
    left = sf3d_setup.missing()
    folder = sf3d_setup.engine_dir()
    return Component("sf3d", "Stable Fast 3D", "model", "a quicker, rougher image-to-3D model",
                     "Stability AI Community License", optin.SF3D.licence_url, sf3d_setup.DOWNLOAD_GB,
                     not left and bool(agreed), str(folder), used(folder), ["git", "uv"], ", ".join(left),
                     installable=supported and bool(agreed) and bool(left), removable=sf3d_setup.ready_marker().is_file(),
                     hint="Apollo sets it up on Apple Silicon and on Linux with an AMD card." if not supported else
                          "The weights are in the Hugging Face cache, which other programs share: remove them there."
                          if agreed else "Off. Agree to the licence before installing.",
                     terms=optin.SF3D.terms, agreed=agreed["country"] if agreed else "")


def _remove_sf3d(c: Component, folder: Path) -> None:
    if folder != sf3d_setup.engine_dir().resolve() or not sf3d_setup.ready_marker().is_file():
        raise RuntimeError(f"{folder} is not a Stable Fast 3D folder Apollo made: not removed")
    shutil.rmtree(folder)


# (place on the Downloads tab, what makes the row or rows)
ROWS = ((300, sf3d),)
RECIPES = {"sf3d": Recipe(setup_module("sf3d_setup"), _remove_sf3d)}
