"""ComfyUI's `ImagePadForOutpaint`: the `basic.image-pad-for-outpaint` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "basic.image-pad-for-outpaint"


NODE = NodeType(
    "image.basic.pad",
    "2d",
    inputs={"image": "image"},
    outputs={"image": ("image", "image"), "mask": ("mask", "mask")},
    params={"left": int, "top": int, "right": int, "bottom": int, "feathering": int},
    defaults={"left": 0, "top": 0, "right": 0, "bottom": 0, "feathering": 40},
    title="ImagePadForOutpaint",
    marks="processed",
)
