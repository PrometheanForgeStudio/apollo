"""The drawings of a sheet, one each: the `image.split-sheet` node."""

from __future__ import annotations

from tools.core.imageops.layout import SHEET_PARTS
from tools.core.workflow.node_type import NodeType


TYPE = "image.split-sheet"


NODE = NodeType(
    "image.split-sheet",
    "2d",
    inputs={"image": "image"},
    # A sheet with fewer drawings leaves the later ones empty.
    outputs={f"part_{n}": ("image", f"part_{n}") for n in range(1, SHEET_PARTS + 1)},
    params={"tolerance": int, "join": int, "smallest": float},
    defaults={"tolerance": 24, "join": 2, "smallest": 0.005},
    title="Split a sheet",
    marks="processed",
)
