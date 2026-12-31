"""The voice changer on the Downloads tab."""

from __future__ import annotations


from hephaestus.components.model import Component, Recipe, setup_module, used
from muse.models.seedvc import install as voice_setup


def voice_changer() -> Component:
    here = not voice_setup.missing()
    return Component("voice-changer", "Voice changer (Seed-VC)", "model",
                     "says a recording again in another voice (Apple Silicon)", "GPL-3.0",
                     "https://huggingface.co/moonbox-dev/Seed-VC-v2-MLX", voice_setup.DOWNLOAD_GB, here,
                     str(voice_setup.folder()), used(voice_setup.folder()) if here else None, ["uv"],
                     "" if here else "not downloaded", installable=voice_setup.supported() and not here,
                     removable=here, hint="" if voice_setup.supported() else "Apple Silicon only.")


# (place on the Downloads tab, what makes the row or rows)
ROWS = ((830, voice_changer),)
RECIPES = {"voice-changer": Recipe(setup_module("voice_setup"), lambda c, folder: voice_setup.remove())}
