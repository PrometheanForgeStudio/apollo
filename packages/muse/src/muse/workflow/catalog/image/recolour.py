"""Repaint the picture: the `image.recolour` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "image.recolour"


NODE = NodeType(
    "image.recolour",
    "flux2-back-view",
    inputs={"image": "image"},
    outputs={"image": ("image", "image")},
    params={"instruction": str, "side": str, "seed": int, "seed_offset": int},
    required=("instruction",),
    title="Repaint the picture",
    marks="generated",
    timeout_s=1800,
    lines=("instruction",),
)
