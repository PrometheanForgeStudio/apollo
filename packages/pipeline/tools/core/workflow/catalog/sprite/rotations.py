"""Turn a top-down sprite every way: the `sprite.rotations` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "sprite.rotations"


NODE = NodeType(
    "sprite.rotations",
    "2d",
    inputs={"image": "image"},
    outputs={"sheet": ("image", "sheet"), "layout": ("json", "layout")},
    params={"directions": int, "padding": int},
    defaults={"directions": 8, "padding": 0},
    title="Turn a top-down sprite every way",
    marks="processed",
)
