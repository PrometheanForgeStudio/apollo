"""Flip and turn: the `image.flip` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "image.flip"


NODE = NodeType(
    "image.flip",
    "2d",
    inputs={"image": "image"},
    outputs={"image": ("image", "image")},
    params={"horizontal": bool, "vertical": bool, "quarter_turns": int},
    defaults={"horizontal": False, "vertical": False, "quarter_turns": 0},
    title="Flip and turn",
    marks="processed",
)
