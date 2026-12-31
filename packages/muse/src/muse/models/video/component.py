"""Video on the Downloads tab."""

from __future__ import annotations


from hephaestus.components.model import Component, Recipe, setup_module, used
from muse.models.video import install as video_setup


def video() -> Component:
    left = video_setup.missing()
    here = not left
    return Component("wan-video", "Video (Wan 2.1 VACE 1.3B)", "model",
                     "draws a video from a description, extends it, fills between pictures, swaps what is in it",
                     "Apache-2.0", f"https://huggingface.co/{video_setup.REPO}", video_setup.DOWNLOAD_GB, here,
                     str(video_setup.snapshot()), used(video_setup.snapshot()) if here else None, ["python-env"],
                     ", ".join(left), installable=not here,
                     hint="The weights are in the Hugging Face cache, which other programs share: remove them there.")


# (place on the Downloads tab, what makes the row or rows)
ROWS = ((930, video),)
RECIPES = {"wan-video": Recipe(setup_module("video_setup"))}
