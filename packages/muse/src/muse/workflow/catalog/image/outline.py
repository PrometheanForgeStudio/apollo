"""Outline a sprite: the `image.outline` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "image.outline"


NODE = NodeType(
    "image.outline",
    "2d",
    inputs={"image": "image"},
    outputs={"image": ("image", "image")},
    params={"colour": str, "thickness": int},
    defaults={"colour": "#000000", "thickness": 1},
    title="Outline a sprite",
    marks="processed",
)
