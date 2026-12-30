"""Swap colours: the `image.swap-colours` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "image.swap-colours"


NODE = NodeType(
    "image.palette.swap",
    "2d",
    inputs={"image": "image"},
    outputs={"image": ("image", "image")},
    params={"swaps": str, "tolerance": int},
    defaults={"tolerance": 0},
    title="Swap colours",
    marks="processed",
    required=("swaps",),
    lines=("swaps",),
)
