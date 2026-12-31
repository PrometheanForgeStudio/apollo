"""Make 16 edge tiles: the `tile.edges` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "tile.edges"


NODE = NodeType(
    "tile.edges",
    "2d",
    inputs={"image": "image", "outer": "image"},
    outputs={"sheet": ("image", "sheet"), "layout": ("json", "layout")},
    params={"tile_size": int, "border": int, "pixel": bool},
    defaults={"tile_size": 64, "border": 0, "pixel": False},
    title="Make 16 edge tiles",
    marks="processed",
)
