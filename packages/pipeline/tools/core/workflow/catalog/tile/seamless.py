"""Make a picture repeat: the `tile.seamless` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "tile.seamless"


NODE = NodeType(
    "tile.seamless",
    "2d",
    inputs={"image": "image"},
    outputs={"image": ("image", "image"), "report": ("report", "report")},
    title="Make a picture repeat",
    marks="processed",
)
