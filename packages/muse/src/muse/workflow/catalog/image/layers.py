"""A graphic design taken apart, front layer first: the `image.layers` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "image.layers"


NODE = NodeType(
    "image.layers",
    "layerd",
    inputs={"image": "image"},
    # A design with fewer layers leaves the later ones empty; the background is always there.
    outputs={name: ("image", name) for name in (*(f"layer_{n}" for n in range(1, 7)), "background")},
    title="Split into layers",
    marks="generated",
    timeout_s=3600,
)
