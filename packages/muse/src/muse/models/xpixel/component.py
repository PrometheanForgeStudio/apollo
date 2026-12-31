"""The XPixel LoRA on the Downloads tab."""

from __future__ import annotations


from hephaestus.components.model import Component
from muse.components import hub
from muse.models.xpixel import provider as pixelize


XPIXEL = (pixelize.REPO, pixelize.REVISION, [pixelize.LORA, "README.md"])


def xpixel() -> Component:
    repo, revision, _ = XPIXEL
    return hub.row("xpixel", "XPixel (pixel-art LoRA)", "redraws a picture as true pixel art", repo, revision, 0.1,
                   "CC-BY-SA-4.0 (credit required, share alike)", pixelize.LORA, ("flux2-klein",))


# (place on the Downloads tab, what makes the row or rows)
ROWS = ((530, xpixel),)
RECIPES = {"xpixel": hub.download(*XPIXEL)}
