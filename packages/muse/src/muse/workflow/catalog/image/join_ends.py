"""Make a panorama's ends meet: the `image.join-ends` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "image.join-ends"


NODE = NodeType(
    "image.join-ends",
    "lama-seam",
    inputs={"image": "image"},
    outputs={"image": ("image", "image")},
    params={"band": float},
    defaults={"band": 0.08},
    limits={"band": (0.01, 0.4)},
    title="Join the two ends",
    marks="generated",
    timeout_s=600,
)
