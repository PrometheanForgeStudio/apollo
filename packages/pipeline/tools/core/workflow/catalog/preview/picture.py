"""Preview: the `preview.picture` node."""

from __future__ import annotations

from tools.core.pipelines.steps.sprite_parts import sprite_preview
from tools.core.workflow.node_type import NodeType


TYPE = "preview.picture"


NODE = NodeType(
    inputs={"image": "image"},
    outputs={"png": ("image", "png")},
    title="Preview",
    builtin=sprite_preview,
    preview=True,
)
