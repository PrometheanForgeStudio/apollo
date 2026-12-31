"""Flip a normal map's green: the `image.normal-convert` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "image.normal-convert"


NODE = NodeType(
    "image.normal-convert",
    "2d",
    inputs={"image": "image"},
    outputs={"image": ("image", "image")},
    title="Flip a normal map's green",
    marks="processed",
)
