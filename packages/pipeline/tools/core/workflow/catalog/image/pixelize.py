"""Redraw as pixel art: the `image.pixelize` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "image.pixelize"


NODE = NodeType(
    "image.pixelize",
    "mflux-pixelize",
    inputs={"image": "image"},
    outputs={"image": ("image", "image")},
    params={"canvas": int, "seed": int, "seed_offset": int},
    defaults={"canvas": 64},
    title="Redraw as pixel art",
    marks="generated",
    timeout_s=1800,
)
