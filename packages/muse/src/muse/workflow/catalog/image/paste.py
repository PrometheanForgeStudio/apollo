"""Paste at a place: the `image.paste` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "image.paste"


NODE = NodeType(
    "image.paste",
    "2d",
    inputs={"image": "image", "patch": "image"},
    outputs={"image": ("image", "image")},
    params={"x": int, "y": int, "feather": int},
    defaults={"x": 0, "y": 0, "feather": 0},
    title="Paste at a place",
    marks="processed",
)
