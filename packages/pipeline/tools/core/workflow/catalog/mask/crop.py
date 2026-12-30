"""Crop to a mask: the `mask.crop` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "mask.crop"


NODE = NodeType(
    "mask.crop",
    "2d",
    inputs={"image": "image", "mask": "mask"},
    outputs={"image": ("image", "image"), "mask": ("mask", "mask"), "region": ("region", "region")},
    params={"padding": int},
    defaults={"padding": 16},
    title="Crop to a mask",
    marks="processed",
)
