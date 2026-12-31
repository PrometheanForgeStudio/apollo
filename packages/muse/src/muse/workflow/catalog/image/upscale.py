"""Upscale 4x with Real-ESRGAN: the `image.upscale` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "image.upscale"


NODE = NodeType(
    "image.upscale",
    "upscale",
    inputs={"image": "image"},
    outputs={"image": ("image", "image")},
    title="Upscale 4x",
    marks="processed",
    timeout_s=1800,
)
