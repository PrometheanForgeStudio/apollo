"""ComfyUI's `ImageToMask`: the `basic.image-to-mask` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "basic.image-to-mask"


NODE = NodeType(
    "image.basic.image-to-mask",
    "2d",
    inputs={"image": "image"},
    outputs={"mask": ("mask", "mask")},
    params={"channel": str},
    defaults={"channel": "red"},
    title="ImageToMask",
    marks="processed",
    choices={"channel": ("red", "green", "blue", "alpha")},
)
