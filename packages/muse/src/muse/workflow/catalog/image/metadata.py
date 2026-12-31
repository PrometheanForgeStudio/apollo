"""What a picture says about itself: the `image.metadata` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "image.metadata"


NODE = NodeType(
    "image.metadata",
    "2d",
    inputs={"image": "image"},
    outputs={"metadata": ("json", "metadata")},
    title="Read a picture's metadata",
    marks="processed",
    preview=True,
)
