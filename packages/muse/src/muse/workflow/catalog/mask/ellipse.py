"""Ellipse mask: the `mask.ellipse` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "mask.ellipse"


NODE = NodeType(
    "mask.ellipse",
    "2d",
    inputs={"image": "image"},
    outputs={"mask": ("mask", "mask")},
    params={"x": float, "y": float, "radius_x": float, "radius_y": float},
    defaults={"x": 0.5, "y": 0.5, "radius_x": 0.5, "radius_y": 0.5},
    title="Ellipse mask",
    marks="processed",
)
