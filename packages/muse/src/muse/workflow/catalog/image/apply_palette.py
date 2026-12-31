"""Draw a picture with a palette: the `image.apply-palette` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "image.apply-palette"


NODE = NodeType(
    "image.palette.apply",
    "2d",
    inputs={"image": "image", "palette": "image"},
    optional_inputs=("palette",),
    outputs={"image": ("image", "image")},
    params={"colours": int, "dither": bool},
    defaults={"colours": 16, "dither": False},
    title="Draw a picture with a palette",
    marks="processed",
)
