"""Set transparency: the `image.set-alpha` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "image.set-alpha"


NODE = NodeType(
    "image.set-alpha",
    "2d",
    inputs={"image": "image", "mask": "mask"},
    outputs={"image": ("image", "image")},
    title="Set transparency",
    marks="processed",
)
