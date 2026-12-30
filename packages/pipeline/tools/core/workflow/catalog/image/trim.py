"""Trim to what is drawn: the `image.trim` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "image.trim"


NODE = NodeType(
    "image.trim",
    "2d",
    inputs={"image": "image"},
    outputs={"image": ("image", "image")},
    params={"padding": int},
    defaults={"padding": 0},
    title="Trim to what is drawn",
    marks="processed",
)
