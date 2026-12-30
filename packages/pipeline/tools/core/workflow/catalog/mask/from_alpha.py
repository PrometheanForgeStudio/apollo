"""Mask from transparency: the `mask.from-alpha` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "mask.from-alpha"


NODE = NodeType(
    "mask.from-alpha",
    "2d",
    inputs={"image": "image"},
    outputs={"mask": ("mask", "mask")},
    title="Mask from transparency",
    marks="processed",
)
