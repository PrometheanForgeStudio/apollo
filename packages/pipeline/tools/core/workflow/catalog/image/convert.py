"""Save in another format: the `image.convert` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "image.convert"


NODE = NodeType(
    "image.convert",
    "2d",
    inputs={"image": "image"},
    outputs={"image": ("image", "image")},
    params={"format": str, "quality": int, "lossless": bool, "compress": bool, "background": str},
    defaults={"format": "jpeg", "quality": 92, "lossless": False, "compress": True, "background": "#ffffff"},
    choices={"format": ("png", "jpeg", "webp", "tga", "tiff", "avif")},
    title="Save in another format",
    marks="processed",
)
