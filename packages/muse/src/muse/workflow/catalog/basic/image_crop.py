"""ComfyUI's `ImageCrop`: the `basic.image-crop` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "basic.image-crop"


NODE = NodeType(
    "image.basic.crop",
    "2d",
    inputs={"image": "image"},
    outputs={"image": ("image", "image")},
    params={"width": int, "height": int, "x": int, "y": int},
    defaults={"width": 512, "height": 512, "x": 0, "y": 0},
    title="ImageCrop",
    marks="processed",
)
