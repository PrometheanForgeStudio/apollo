"""Mask from brightness: the `mask.threshold` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "mask.threshold"


NODE = NodeType(
    "mask.threshold",
    "2d",
    inputs={"image": "image"},
    outputs={"mask": ("mask", "mask")},
    params={"threshold": float},
    defaults={"threshold": 127.5},
    title="Mask from brightness",
    marks="processed",
)
