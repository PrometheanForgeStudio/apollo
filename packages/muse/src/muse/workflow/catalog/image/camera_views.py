"""One object from four camera angles, as a 2 x 2 sheet: the `image.camera-views` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "image.camera-views"


NODE = NodeType(
    "image.camera-views",
    "mflux-camera-views",
    inputs={"image": "image"},
    outputs={"image": ("image", "image")},
    params={"seed": int},
    defaults={"seed": 1},
    title="Draw other camera angles",
    marks="generated",
    timeout_s=3600,
)
