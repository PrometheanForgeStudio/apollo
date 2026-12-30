"""Grow, soften or invert a mask: the `mask.adjust` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "mask.adjust"


NODE = NodeType(
    "mask.adjust",
    "2d",
    inputs={"mask": "mask"},
    outputs={"mask": ("mask", "mask")},
    params={"grow": int, "blur": int, "invert": bool},
    defaults={"grow": 0, "blur": 0, "invert": False},
    title="Grow, soften or invert a mask",
    marks="processed",
)
