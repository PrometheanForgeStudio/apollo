"""Change a picture as an instruction says: the `image.edit` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "image.edit"


NODE = NodeType(
    "image.edit",
    "flux2-back-view",
    inputs={"image": "image"},
    # Further pictures the instruction can speak of: "the second picture".
    many={"image_": ("image", "[2-4]")},
    optional_many=True,
    outputs={"image": ("image", "image")},
    params={"instruction": str, "seed": int, "seed_offset": int},
    required=("instruction",),
    title="Edit a picture",
    marks="generated",
    timeout_s=1800,
    lines=("instruction",),
)
