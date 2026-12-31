"""ACE-Step on the Downloads tab."""

from __future__ import annotations

import shutil
from pathlib import Path

from hephaestus.components.model import Component, Recipe, setup_module, used
from muse.models.acestep import install as acestep_setup
from muse.lib.ai_defaults import acestep_dir


def ace_step() -> Component:
    left = acestep_setup.missing()
    folder = acestep_dir()
    return Component("ace-step", "ACE-Step 1.5", "model", "makes music from a description",
                     "MIT code and weights", f"https://huggingface.co/{acestep_setup.WEIGHTS_REPO}", acestep_setup.DOWNLOAD_GB,
                     not left, str(folder), used(folder / "checkpoints"), ["git", "uv"], ", ".join(left),
                     installable=bool(left), removable=(folder / acestep_setup.MARKER).is_file(),
                     hint="" if (folder / acestep_setup.MARKER).is_file() or left else
                     "Apollo did not put this checkout here: remove it yourself.")


def _remove_ace_step(c: Component, folder: Path) -> None:
    shutil.rmtree(folder)         # only a checkout Apollo made (it left its marker there)


# (place on the Downloads tab, what makes the row or rows)
ROWS = ((800, ace_step),)
RECIPES = {"ace-step": Recipe(setup_module("acestep_setup"), _remove_ace_step)}
