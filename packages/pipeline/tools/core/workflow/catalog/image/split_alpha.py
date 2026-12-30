"""Split off transparency: the `image.split-alpha` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "image.split-alpha"


NODE = NodeType(
    "image.split-alpha",
    "2d",
    inputs={"image": "image"},
    outputs={"image": ("image", "image"), "mask": ("mask", "mask")},
    title="Split off transparency",
    marks="processed",
)
