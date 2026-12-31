"""ComfyUI's `InvertMask`: the `basic.invert-mask` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "basic.invert-mask"


NODE = NodeType(
    "image.basic.invert-mask",
    "2d",
    inputs={"mask": "mask"},
    outputs={"mask": ("mask", "mask")},
    title="InvertMask",
    marks="processed",
)
