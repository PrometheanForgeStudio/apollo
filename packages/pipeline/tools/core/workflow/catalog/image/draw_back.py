"""Draw the back: the `image.draw-back` node."""

from __future__ import annotations

from tools.core.workflow.catalog.shared import SEEDED
from tools.core.workflow.node_type import NodeType


TYPE = "image.draw-back"


NODE = NodeType(
    "image.draw-back",
    "flux2-back-view",
    inputs={"image": "image"},
    outputs={"image": ("image", "image")},
    params=SEEDED,
    title="Draw the back",
    marks="generated",
    timeout_s=1800,
)
