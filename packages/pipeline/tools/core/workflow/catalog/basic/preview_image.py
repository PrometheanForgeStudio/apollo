"""ComfyUI's `PreviewImage`: the `basic.preview-image` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "basic.preview-image"


NODE = NodeType(
    "image.basic.preview",
    "2d",
    inputs={"images": "image"},
    outputs={"image": ("image", "image")},
    title="PreviewImage",
    marks="processed",
    preview=True,
)
