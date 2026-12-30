"""Normal map from height: the `image.normal-from-height` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "image.normal-from-height"


NODE = NodeType(
    "image.normal-from-height",
    "2d",
    inputs={"image": "image"},
    outputs={"image": ("image", "image")},
    params={"strength": float, "convention": str},
    defaults={"strength": 1.0, "convention": "opengl"},
    choices={"convention": ("opengl", "directx")},
    title="Normal map from height",
    marks="processed",
)
