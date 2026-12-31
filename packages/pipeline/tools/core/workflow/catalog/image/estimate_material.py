"""A picture's material maps, estimated by a model: the `image.estimate-material` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "image.estimate-material"


NODE = NodeType(
    "image.estimate-material",
    "marigold",
    inputs={"image": "image"},
    outputs={name: ("image", name) for name in ("albedo", "roughness", "metallic")},
    params={"steps": int, "size": int, "seed": int},
    defaults={"steps": 4, "size": 768, "seed": 0},
    limits={"steps": (1, 50), "size": (256, 1536)},
    title="Estimate material maps",
    marks="generated",
    timeout_s=3600,
)
