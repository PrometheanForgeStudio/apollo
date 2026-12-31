"""Split channels: the `image.split-channels` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "image.split-channels"


NODE = NodeType(
    "image.split-channels",
    "2d",
    inputs={"image": "image"},
    outputs={c: ("mask", c) for c in ("red", "green", "blue", "alpha")},
    title="Split channels",
    marks="processed",
)
