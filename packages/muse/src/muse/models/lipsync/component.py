"""Lipsync on the Downloads tab."""

from __future__ import annotations


from hephaestus.components.model import Component, Recipe, setup_module, used
from muse.models.lipsync import install as lipsync_setup


def lipsync() -> Component:
    left = lipsync_setup.missing()
    here = not left
    return Component("lipsync", "Lipsync (MuseTalk 1.5)", "model", "moves a mouth to speech", "MIT",
                     "https://github.com/TMElyralab/MuseTalk", lipsync_setup.DOWNLOAD_GB, here,
                     str(lipsync_setup.folder()), used(lipsync_setup.folder()) if here else None,
                     ["python-env", "faces"], ", ".join(left), installable=not here, removable=here)


# (place on the Downloads tab, what makes the row or rows)
ROWS = ((950, lipsync),)
RECIPES = {"lipsync": Recipe(setup_module("lipsync_setup"), lambda c, folder: lipsync_setup.remove())}
