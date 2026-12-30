"""Lay frames out as a sheet: the `sprite.sheet` node."""

from __future__ import annotations

from tools.core.workflow.catalog.shared import NUMBERED
from tools.core.workflow.node_type import NodeType


TYPE = "sprite.sheet"


NODE = NodeType(
    "sprite.sheet",
    "2d",
    outputs={"sheet": ("image", "sheet"), "layout": ("json", "layout")},
    params={"columns": int, "padding": int},
    defaults={"columns": 0, "padding": 0},
    title="Lay frames out as a sheet",
    marks="processed",
    many={"image_": ("image", NUMBERED)},
)
