"""ComfyUI's `ImageCompositeMasked`: the `basic.image-composite-masked` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "basic.image-composite-masked"


NODE = NodeType(
    "image.basic.composite",
    "2d",
    inputs={"destination": "image", "source": "image", "mask": "mask"},
    outputs={"image": ("image", "image")},
    params={"x": int, "y": int, "resize_source": bool},
    defaults={"x": 0, "y": 0, "resize_source": False},
    title="ImageCompositeMasked",
    marks="processed",
    optional_inputs=("mask",),
)
