"""UniRig on the Downloads tab."""

from __future__ import annotations

import shutil
from pathlib import Path

from hephaestus.components.model import Component, Recipe, setup_module, used
from muse.models.unirig import install as unirig_setup


def unirig() -> Component:
    supported = unirig_setup.supported()
    left = unirig_setup.missing()
    folder = unirig_setup.engine_dir()
    return Component("unirig", "UniRig auto-rig", "model", "a second skeleton fitter, for NVIDIA cards (8 GB)",
                     "MIT code and checkpoints (parts of the code GPL-3.0); training data unchecked",
                     f"https://huggingface.co/{unirig_setup.WEIGHTS_REPO}", unirig_setup.DOWNLOAD_GB, not left,
                     str(folder), used(folder), ["git", "uv"], ", ".join(left),
                     installable=supported and bool(left), removable=unirig_setup.marker().is_file(),
                     hint="Unproven: Apollo has not run it on an NVIDIA card. Needs the CUDA 12 toolkit (nvcc) "
                          "and libEGL." if supported else "Linux with an NVIDIA card only for now.")


def _remove_unirig(c: Component, folder: Path) -> None:
    if folder != unirig_setup.engine_dir().resolve() or not unirig_setup.marker().is_file():
        raise RuntimeError(f"{folder} is not a UniRig folder Apollo made: not removed")
    shutil.rmtree(folder)


# (place on the Downloads tab, what makes the row or rows)
ROWS = ((1100, unirig),)
RECIPES = {"unirig": Recipe(setup_module("unirig_setup"), _remove_unirig)}
