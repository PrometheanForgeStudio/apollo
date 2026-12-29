"""Draw the front: the `image.draw-front` node."""

from __future__ import annotations

from tools.core.workflow.catalog.shared import SEEDED
from tools.core.workflow.node_type import NodeType


TYPE = "image.draw-front"


NODE = NodeType(
    "image.draw-front",
    "flux2-back-view",
    inputs={"image": "image"},
    outputs={"image": ("image", "image")},
    params=SEEDED,
    title="Draw the front",
    marks="generated",
    timeout_s=1800,
)
