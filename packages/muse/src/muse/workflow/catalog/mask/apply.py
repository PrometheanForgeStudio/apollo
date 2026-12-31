"""Cut a picture out with a mask: the `mask.apply` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "mask.apply"


NODE = NodeType(
    "mask.apply",
    "2d",
    inputs={"image": "image", "mask": "mask"},
    outputs={"image": ("image", "image")},
    title="Cut a picture out with a mask",
    marks="processed",
)
