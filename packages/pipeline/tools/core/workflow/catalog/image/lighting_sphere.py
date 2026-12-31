"""A lit ball that stands for a light: the `image.lighting-sphere` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "image.lighting-sphere"


NODE = NodeType(
    "image.lighting-sphere",
    "2d",
    outputs={"image": ("image", "image")},
    params={"size": int, "azimuth": float, "elevation": float, "intensity": float, "ambient": float, "colour": str},
    defaults={"size": 512, "azimuth": 65.0, "elevation": 25.0, "intensity": 1.0, "ambient": 0.08, "colour": "#ffd6a3"},
    limits={"azimuth": (-180.0, 180.0), "elevation": (-90.0, 90.0), "intensity": (0.0, 4.0), "ambient": (0.0, 1.0)},
    title="Picture a light",
    marks="processed",
)
