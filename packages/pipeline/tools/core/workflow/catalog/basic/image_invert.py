"""ComfyUI's `ImageInvert`: the `basic.image-invert` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "basic.image-invert"


NODE = NodeType(
    "image.basic.invert",
    "2d",
    inputs={"image": "image"},
    outputs={"image": ("image", "image")},
    title="ImageInvert",
    marks="processed",
)
