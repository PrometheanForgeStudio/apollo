"""Draw one part: the `image.part` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "image.part"


NODE = NodeType(
    "image.part",
    "mflux-part",
    inputs={"image": "image"},
    outputs={"image": ("image", "image")},
    params={"what": str, "seed": int, "seed_offset": int},
    required=("what",),
    title="Draw one part",
    marks="generated",
    timeout_s=1800,
)
