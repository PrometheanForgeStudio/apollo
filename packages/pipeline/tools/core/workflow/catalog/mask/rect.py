"""Rectangle mask: the `mask.rect` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "mask.rect"


NODE = NodeType(
    "mask.rect",
    "2d",
    inputs={"image": "image"},
    outputs={"mask": ("mask", "mask")},
    params={"left": float, "top": float, "right": float, "bottom": float},
    defaults={"left": 0.0, "top": 0.0, "right": 1.0, "bottom": 1.0},
    title="Rectangle mask",
    marks="processed",
)
