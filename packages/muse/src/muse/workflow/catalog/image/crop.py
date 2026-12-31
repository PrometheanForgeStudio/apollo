"""Crop by numbers: the `image.crop` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "image.crop"


NODE = NodeType(
    "image.crop",
    "2d",
    inputs={"image": "image"},
    outputs={"image": ("image", "image"), "region": ("region", "region")},
    params={"x": int, "y": int, "width": int, "height": int},
    defaults={"x": 0, "y": 0, "width": 0, "height": 0},
    title="Crop by numbers",
    marks="processed",
)
