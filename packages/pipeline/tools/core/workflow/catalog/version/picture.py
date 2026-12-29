"""Take the picture of a version: the `version.picture` node."""

from __future__ import annotations

from tools.core.pipelines.steps.sprite_parts import parts_base
from tools.core.workflow.node_type import NodeType


TYPE = "version.picture"


NODE = NodeType(
    outputs={"image": ("image", "picture")},
    params={"version": str},
    required=("version",),
    title="Take the picture of a version",
    marks="generated",
    builtin=parts_base,
)
