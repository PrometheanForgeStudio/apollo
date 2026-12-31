"""Brush the picture: the `image.brush` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "image.brush"


NODE = NodeType(
    "image.brush",
    "flux2-back-view",
    inputs={"image": "image", "mask": "mask"},
    outputs={"image": ("image", "image")},
    params={"instruction": str, "seed": int, "seed_offset": int},
    required=("instruction",),
    title="Brush the picture",
    marks="generated",
    timeout_s=1800,
    lines=("instruction",),
)
