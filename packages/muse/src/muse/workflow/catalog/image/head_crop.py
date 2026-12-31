"""Crop and upscale the head: the `image.head-crop` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "image.head-crop"


NODE = NodeType(
    "image.head-crop",
    "head-crop",
    inputs={"body": "mesh", "rig": "mesh", "cutout": "image"},
    outputs={"image": ("image", "image"), "report": ("crop-report", "report")},
    title="Crop and upscale the head",
    marks="generated",
    timeout_s=900,
    crops_head=True,
)
