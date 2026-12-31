"""Marigold on the Downloads tab."""

from __future__ import annotations


from hephaestus.components.model import Component, Recipe, setup_module, used
from muse.models.marigold import install as pbr_setup


def marigold() -> Component:
    left = pbr_setup.missing()
    here = not left
    return Component("marigold", "Material maps (Marigold)", "model",
                     "estimates a picture's albedo, roughness and metalness", "CreativeML OpenRAIL++-M",
                     f"https://huggingface.co/{pbr_setup.REPO}", pbr_setup.DOWNLOAD_GB, here, str(pbr_setup.snapshot()),
                     used(pbr_setup.snapshot()) if here else None, ["python-env"], ", ".join(left),
                     installable=not here,
                     hint="The weights are in the Hugging Face cache, which other programs share: remove them there.")


# (place on the Downloads tab, what makes the row or rows)
ROWS = ((910, marigold),)
RECIPES = {"marigold": Recipe(setup_module("pbr_setup"))}
