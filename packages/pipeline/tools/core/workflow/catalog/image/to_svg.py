"""A picture traced into shapes: the `image.to-svg` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "image.to-svg"


NODE = NodeType(
    "image.to-svg",
    "2d",
    inputs={"image": "image"},
    outputs={"svg": ("svg", "svg")},
    params={"colours": int, "tolerance": float, "smallest_px": int},
    defaults={"colours": 12, "tolerance": 1.0, "smallest_px": 4},
    limits={"colours": (2, 64), "tolerance": (0, 10), "smallest_px": (0, 10000)},
    title="Trace into SVG",
    marks="processed",
)
