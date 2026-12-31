"""vision on the Downloads tab."""

from __future__ import annotations


from hephaestus.components.model import Component, Recipe, setup_module, used
from muse.models.vision import install as vision_setup


def vision() -> Component:
    here = not vision_setup.missing()
    return Component("vision", "Vision (Metric3D, MediaPipe pose)", "model",
                     "estimates depth and normals, and reads body pose from pictures and videos",
                     "BSD-2-Clause and Apache-2.0; the model files' own terms not fully verified",
                     "https://github.com/YvanYin/Metric3D", vision_setup.DOWNLOAD_GB, here, str(vision_setup.folder()),
                     used(vision_setup.folder()) if here else None, ["uv"], "" if here else "not downloaded",
                     installable=not here, removable=here)


# (place on the Downloads tab, what makes the row or rows)
ROWS = ((1240, vision),)
RECIPES = {"vision": Recipe(setup_module("vision_setup"), lambda c, folder: vision_setup.remove())}
