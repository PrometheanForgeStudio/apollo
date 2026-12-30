"""ComfyUI's `SaveImage`: the `basic.save-image` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "basic.save-image"


NODE = NodeType(
    "image.basic.save",
    "2d",
    inputs={"images": "image"},
    outputs={"image": ("image", "image")},
    params={"filename_prefix": str},
    defaults={"filename_prefix": "ComfyUI"},
    title="SaveImage",
    marks="processed",
)
