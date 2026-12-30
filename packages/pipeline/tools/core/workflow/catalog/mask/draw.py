"""Mask from boxes and points: the `mask.draw` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "mask.draw"


NODE = NodeType(
    "mask.draw",
    "2d",
    inputs={"image": "image"},
    outputs={"mask": ("mask", "mask")},
    # Parts of the picture from 0 to 1: a box is "left top right bottom", a point "x y".
    params={"boxes": str, "points": str, "radius": float},
    defaults={"boxes": "", "points": "", "radius": 0.05},
    lines=("boxes", "points"),
    title="Mask from boxes and points",
    marks="processed",
)
