"""Draw the side: the `image.draw-side` node."""

from __future__ import annotations

from tools.core.workflow.catalog.shared import SEEDED
from tools.core.workflow.node_type import NodeType


TYPE = "image.draw-side"


NODE = NodeType(
    "image.draw-side",
    "flux2-back-view",
    inputs={"image": "image"},
    outputs={"image": ("image", "image")},
    params=SEEDED,
    title="Draw the side",
    marks="generated",
    timeout_s=1800,
)
