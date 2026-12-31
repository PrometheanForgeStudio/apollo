"""MOSS-SoundEffect on the Downloads tab."""

from __future__ import annotations


from hephaestus.components.model import Component, Recipe, setup_module, used
from muse.models.moss import install as moss_setup


def moss_sfx() -> Component:
    left = moss_setup.missing()
    here = not left
    return Component("moss-sfx", "MOSS-SoundEffect v2.0", "model",
                     "makes realistic sound effects from a description (Apple Silicon)", "Apache-2.0",
                     f"https://huggingface.co/{moss_setup.WEIGHTS_REPO}", moss_setup.DOWNLOAD_GB, here, str(moss_setup.env_dir()),
                     used(moss_setup.weights_dir()), ["git", "uv"], ", ".join(left),
                     installable=moss_setup.supported() and not here,
                     hint="The weights are in the Hugging Face cache, which other programs share: remove them "
                          "there." if moss_setup.supported() else "Apple Silicon only.")


# (place on the Downloads tab, what makes the row or rows)
ROWS = ((810, moss_sfx),)
RECIPES = {"moss-sfx": Recipe(setup_module("moss_setup"))}
