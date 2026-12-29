"""Make the tileset: the `image.tiles` node."""

from __future__ import annotations

from tools.core.workflow.catalog.shared import NUMBERED
from tools.core.workflow.node_type import NodeType


TYPE = "image.tiles"


NODE = NodeType(
    "image.tiles",
    "2d",
    outputs={"atlas": ("image", "atlas"), "resource": ("resource", "resource"), "layout": ("tileset", "layout")},
    params={"tile_size": int, "cell_size": int, "pixel": bool, "seamless": bool},
    defaults={"tile_size": 64, "cell_size": None, "pixel": False, "seamless": True},
    title="Make the tileset",
    marks="processed",
    many={"image_": ("image", NUMBERED)},
)
