"""Make a GIF: the `image.gif` node."""

from __future__ import annotations

from tools.core.workflow.catalog.shared import NUMBERED
from tools.core.workflow.node_type import NodeType


TYPE = "image.gif"


NODE = NodeType(
    "image.gif",
    "2d",
    outputs={"image": ("image", "image")},
    params={"fps": int, "loop": bool},
    defaults={"fps": 10, "loop": True},
    many={"image_": ("image", NUMBERED)},
    title="Make a GIF",
    marks="processed",
)
