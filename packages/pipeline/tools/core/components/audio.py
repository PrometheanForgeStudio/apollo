"""The music and sound effect models."""

from __future__ import annotations

import shutil
from pathlib import Path

from tools.core import acestep_setup
from tools.core import moss_setup
from tools.core.components.model import Component, Recipe, setup_module, used
from tools.lib.ai_defaults import acestep_dir


def ace_step() -> Component:
    left = acestep_setup.missing()
    folder = acestep_dir()
    return Component("ace-step", "ACE-Step 1.5", "model", "makes music from a description",
                     "MIT code and weights", f"https://huggingface.co/{acestep_setup.WEIGHTS_REPO}", acestep_setup.DOWNLOAD_GB,
                     not left, str(folder), used(folder / "checkpoints"), ["git", "uv"], ", ".join(left),
                     installable=bool(left), removable=(folder / acestep_setup.MARKER).is_file(),
                     hint="" if (folder / acestep_setup.MARKER).is_file() or left else
                     "Apollo did not put this checkout here: remove it yourself.")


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


def _remove_ace_step(c: Component, folder: Path) -> None:
    shutil.rmtree(folder)         # only a checkout Apollo made (it left its marker there)


RECIPES = {
    "ace-step": Recipe(setup_module("acestep_setup"), _remove_ace_step),
    "moss-sfx": Recipe(setup_module("moss_setup")),
}
