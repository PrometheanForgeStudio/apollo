"""Take a part of a version: the `version.part` node."""

from __future__ import annotations

from tools.core.pipelines.steps.sprite_parts import part_drawing
from tools.core.workflow.node_type import NodeType


TYPE = "version.part"


def configure(nid, values, inputs, params, title):
    return values, title, part_drawing(values["part"])


NODE = NodeType(
    outputs={"image": ("image", "image")},
    params={"version": str, "part": str},
    required=("version", "part"),
    title="Take a part of a version",
    marks="generated",
    configure=configure,
)
