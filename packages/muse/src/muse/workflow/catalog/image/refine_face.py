"""A sharper face: the `image.refine-face` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "image.refine-face"


NODE = NodeType(
    "image.refine-face",
    "gfpgan",
    inputs={"image": "image"},
    outputs={"image": ("image", "image")},
    params={"amount": float},
    defaults={"amount": 0.8},
    limits={"amount": (0.0, 1.0)},
    title="Sharpen a face",
    marks="generated",
    timeout_s=900,
)
