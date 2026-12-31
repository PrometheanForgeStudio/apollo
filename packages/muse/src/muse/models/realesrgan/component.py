"""Real-ESRGAN on the Downloads tab."""

from __future__ import annotations


from hephaestus.components.model import Component, Recipe, setup_module, used
from muse.models.realesrgan import install as esrgan_setup


def esrgan() -> Component:
    here = esrgan_setup.installed()
    return Component("realesrgan", "Real-ESRGAN x4plus", "model", "Upscale 4x, and the head crop for a hero face",
                     "BSD-3-Clause", "https://github.com/xinntao/Real-ESRGAN", 0.07, here, str(esrgan_setup.folder()),
                     used(esrgan_setup.folder()), [], "" if here else "weights not downloaded",
                     installable=not here, removable=esrgan_setup.weights().is_file())


# (place on the Downloads tab, what makes the row or rows)
ROWS = ((900, esrgan),)
RECIPES = {
    # only the file Apollo downloaded, never its folder
    "realesrgan": Recipe(setup_module("realesrgan_setup"), lambda c, folder: esrgan_setup.weights().unlink()),
}
