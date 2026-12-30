"""Read the true pixels of enlarged pixel art: the `image.snap-pixels` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "image.snap-pixels"


NODE = NodeType(
    "image.snap-pixels",
    "2d",
    inputs={"image": "image"},
    outputs={"image": ("image", "image")},
    params={"block": int},
    defaults={"block": 0},
    title="Read the true pixels of enlarged pixel art",
    marks="processed",
)
