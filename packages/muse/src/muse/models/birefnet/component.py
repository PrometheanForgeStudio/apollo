"""BiRefNet on the Downloads tab."""

from __future__ import annotations


from hephaestus.components.model import Component
from muse.components import hub


BIREFNET = ("ZhengPeng7/BiRefNet", "ee8863f3d5a45cee9a24359528309b5b8b8ced06", None)


def birefnet() -> Component:
    repo, revision, _ = BIREFNET
    return hub.row("birefnet", "BiRefNet", "removes picture backgrounds", repo, revision, 0.9, "MIT", "model.safetensors")


# (place on the Downloads tab, what makes the row or rows)
ROWS = ((510, birefnet),)
RECIPES = {"birefnet": hub.download(*BIREFNET)}
