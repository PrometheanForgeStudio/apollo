"""Take a GIF apart: the `image.gif-frames` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "image.gif-frames"


NODE = NodeType(
    "image.gif-frames",
    "2d",
    inputs={"image": "image"},
    outputs={"sheet": ("image", "sheet"), "layout": ("json", "layout")},
    params={"columns": int},
    defaults={"columns": 0},
    title="Take a GIF apart",
    marks="processed",
)
