"""Remove the background: the `image.remove-background` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "image.remove-background"


NODE = NodeType(
    "image.remove-background",
    "birefnet",
    inputs={"image": "image"},
    outputs={"image": ("image", "image")},
    title="Remove the background",
    flat_is_generated=True,
)
