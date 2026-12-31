"""kimodo on the Downloads tab."""

from __future__ import annotations

import sys

from hephaestus.components.model import Component, Recipe, setup_module, used
from muse.models.kimodo import install as kimodo_setup


def kimodo() -> Component:
    here = not kimodo_setup.missing()
    return Component("kimodo", "Text to motion (Kimodo)", "model", "makes a person's movement from a description",
                     "NVIDIA Open Model License (motion), Apache-2.0 (text encoder)",
                     "https://github.com/ch1ppyone/kimodo-mlx", kimodo_setup.DOWNLOAD_GB, here,
                     str(kimodo_setup.folder()), used(kimodo_setup.folder()) if here else None, ["uv"],
                     "" if here else "not downloaded", installable=not here and sys.platform == "darwin",
                     removable=here)


# (place on the Downloads tab, what makes the row or rows)
ROWS = ((1250, kimodo),)
RECIPES = {"kimodo": Recipe(setup_module("kimodo_setup"), lambda c, folder: kimodo_setup.remove())}
