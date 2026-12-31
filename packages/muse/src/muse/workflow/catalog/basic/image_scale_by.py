"""ComfyUI's `ImageScaleBy`: the `basic.image-scale-by` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "basic.image-scale-by"


NODE = NodeType(
    "image.basic.scale-by",
    "2d",
    inputs={"image": "image"},
    outputs={"image": ("image", "image")},
    params={"upscale_method": str, "scale_by": float},
    defaults={"upscale_method": "nearest-exact", "scale_by": 1.0},
    title="ImageScaleBy",
    marks="processed",
    choices={"upscale_method": ("nearest-exact", "bilinear", "area", "bicubic", "lanczos")},
)
