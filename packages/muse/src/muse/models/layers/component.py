"""Layers on the Downloads tab."""

from __future__ import annotations


from hephaestus.components.model import Component, Recipe, setup_module, used
from muse.models.layers import install as layers_setup


def layers() -> Component:
    left = layers_setup.missing()
    here = not left
    return Component("layers", "Layers (LayerD, LaMa)", "model", "takes a graphic design apart into layers",
                     "Apache-2.0", "https://github.com/CyberAgentAILab/LayerD", layers_setup.DOWNLOAD_GB, here,
                     str(layers_setup.snapshot()), used(layers_setup.snapshot()) if here else None,
                     ["python-env", "vision"], ", ".join(left), installable=not here, removable=here)


# (place on the Downloads tab, what makes the row or rows)
ROWS = ((920, layers),)
RECIPES = {"layers": Recipe(setup_module("layers_setup"), lambda c, folder: layers_setup.remove())}
