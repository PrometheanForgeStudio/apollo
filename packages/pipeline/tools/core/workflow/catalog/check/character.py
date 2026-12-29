"""Validate (character-3d profile): the `check.character` node."""

from __future__ import annotations

from tools.core.pipelines.steps.validate_character import validate_character
from tools.core.workflow.node_type import NodeType


TYPE = "check.character"


NODE = NodeType(
    inputs={"mesh": "mesh", "processing": "report"},
    optional_inputs=("processing",),
    outputs={"report": ("report", "report")},
    params={"max_triangles": int, "target_height_m": float, "max_texture_px": int},
    defaults={"max_texture_px": 2048},
    title="Validate (character-3d profile)",
    marks="validated",
    builtin=validate_character,
    slot="check",
)
