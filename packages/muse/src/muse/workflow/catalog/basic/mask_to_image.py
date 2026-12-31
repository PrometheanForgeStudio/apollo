"""ComfyUI's `MaskToImage`: the `basic.mask-to-image` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "basic.mask-to-image"


NODE = NodeType(
    "image.basic.mask-to-image",
    "2d",
    inputs={"mask": "mask"},
    outputs={"image": ("image", "image")},
    title="MaskToImage",
    marks="processed",
)
