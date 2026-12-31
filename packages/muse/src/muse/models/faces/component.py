"""Faces on the Downloads tab."""

from __future__ import annotations


from hephaestus.components.model import Component, Recipe, setup_module, used
from muse.models.faces import install as faces_setup


def faces() -> Component:
    left = faces_setup.missing()
    here = not left
    return Component("faces", "Faces (GFPGAN, MediaPipe)", "model", "finds faces and sharpens them",
                     "Apache-2.0, with parts under other terms", "https://github.com/TencentARC/GFPGAN",
                     faces_setup.DOWNLOAD_GB, here, str(faces_setup.folder()),
                     used(faces_setup.folder()) if here else None, ["vision"], ", ".join(left),
                     installable=not here, removable=here)


# (place on the Downloads tab, what makes the row or rows)
ROWS = ((940, faces),)
RECIPES = {"faces": Recipe(setup_module("faces_setup"), lambda c, folder: faces_setup.remove())}
