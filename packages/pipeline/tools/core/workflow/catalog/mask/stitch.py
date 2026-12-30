"""Put a crop back: the `mask.stitch` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "mask.stitch"


NODE = NodeType(
    "mask.stitch",
    "2d",
    inputs={"image": "image", "patch": "image", "region": "region", "mask": "mask"},
    optional_inputs=("mask",),
    outputs={"image": ("image", "image")},
    title="Put a crop back",
    marks="processed",
)
