"""ComfyUI's `ImageScale`: the `basic.image-scale` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "basic.image-scale"


NODE = NodeType(
    "image.basic.scale",
    "2d",
    inputs={"image": "image"},
    outputs={"image": ("image", "image")},
    params={"upscale_method": str, "width": int, "height": int, "crop": str},
    defaults={"upscale_method": "nearest-exact", "width": 512, "height": 512, "crop": "disabled"},
    title="ImageScale",
    marks="processed",
    choices={"upscale_method": ("nearest-exact", "bilinear", "area", "bicubic", "lanczos"), "crop": ("disabled", "center")},
)
