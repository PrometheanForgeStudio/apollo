"""Draw a normal map of a picture: the `image.draw-normal-map` node."""

from __future__ import annotations

from tools.core.workflow.catalog.shared import SEEDED
from tools.core.workflow.node_type import NodeType


TYPE = "image.draw-normal-map"


NODE = NodeType(
    "image.draw-normal-map",
    "direct3d-normals",
    inputs={"image": "image"},
    outputs={"image": ("image", "image")},
    params=SEEDED,
    title="Draw a normal map (Qwen)",
    marks="generated",
    timeout_s=3600,
)
