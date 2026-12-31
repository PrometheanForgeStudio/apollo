"""Combine channels: the `image.combine-channels` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "image.combine-channels"


NODE = NodeType(
    "image.combine-channels",
    "2d",
    inputs={c: "mask|image" for c in ("red", "green", "blue", "alpha")},
    optional_inputs=("red", "green", "blue", "alpha"),
    outputs={"image": ("image", "image")},
    title="Combine channels",
    marks="processed",
)
