"""Resize: the `image.resize` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "image.resize"


NODE = NodeType(
    "image.resize",
    "2d",
    inputs={"image": "image"},
    outputs={"image": ("image", "image")},
    params={"width": int, "height": int, "scale": float, "filter": str},
    defaults={"width": None, "height": None, "scale": 2.0, "filter": "nearest"},
    title="Resize",
    marks="processed",
    choices={"filter": ("nearest", "bilinear", "bicubic", "smooth")},
)
