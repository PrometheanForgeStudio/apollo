"""Key out a flat background: the `image.key` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "image.key"


NODE = NodeType(
    "image.key",
    "2d",
    inputs={"image": "image"},
    outputs={"image": ("image", "image"), "mask": ("mask", "mask")},
    params={"colour": str, "tolerance": int, "edges_only": bool},
    defaults={"colour": "", "tolerance": 24, "edges_only": True},
    title="Key out a flat background",
    marks="processed",
)
