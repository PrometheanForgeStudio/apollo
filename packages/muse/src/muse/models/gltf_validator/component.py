"""gltf-validator on the Downloads tab."""

from __future__ import annotations

from pathlib import Path

from hephaestus.components.model import Component, Recipe, setup_module
from muse.models.gltf_validator import install as gltf_validator_setup


def validator() -> Component:
    here = gltf_validator_setup.installed()
    node = gltf_validator_setup.node()
    return Component("gltf-validator", "glTF Validator", "tool", "checks a model file against the glTF standard",
                     "Apache-2.0", "https://github.com/KhronosGroup/glTF-Validator", 0.001, here and bool(node),
                     str(gltf_validator_setup.folder()), None, [], "" if here and node else
                     "Node.js not found" if here else "not downloaded",
                     installable=not here, removable=here,
                     hint="" if node else "It runs with Node.js: install that too.")


def _remove_validator(c: Component, folder: Path) -> None:
    for name in gltf_validator_setup.FILES:      # only the files Apollo wrote
        (gltf_validator_setup.folder() / name).unlink(missing_ok=True)


# (place on the Downloads tab, what makes the row or rows)
ROWS = ((1210, validator),)
RECIPES = {"gltf-validator": Recipe(setup_module("gltf_validator_setup"), _remove_validator)}
