"""gltfpack on the Downloads tab."""

from __future__ import annotations


from hephaestus.components.model import Component, Recipe, setup_module
from muse.models.gltfpack import install as gltfpack_setup


def gltfpack_tool() -> Component:
    found = gltfpack_setup.native()
    other = gltfpack_setup.executable()
    mine = gltfpack_setup.ours().is_file()
    return Component("gltfpack", "gltfpack", "tool", "meshopt and KTX2 copies of finished models, for the web", "MIT",
                     "https://github.com/zeux/meshoptimizer", 0.002, bool(found), found or str(gltfpack_setup.folder()),
                     None, [], "" if found else "the one on this machine cannot write KTX2" if other else "not found",
                     installable=not found and gltfpack_setup.build() is not None, removable=mine,
                     hint="" if found or gltfpack_setup.build() else "No release build for this machine.")


# (place on the Downloads tab, what makes the row or rows)
ROWS = ((1200, gltfpack_tool),)
RECIPES = {"gltfpack": Recipe(setup_module("gltfpack_setup"), lambda c, folder: gltfpack_setup.ours().unlink())}
