"""Validate (prop-3d profile): the `check.prop` node."""

from __future__ import annotations

from tools.core.pipelines.steps.validate_prop import validate_prop
from tools.core.workflow.node_type import NodeType


TYPE = "check.prop"


NODE = NodeType(
    inputs={"mesh": "mesh", "processing": "report"},
    optional_inputs=("processing",),
    outputs={"report": ("report", "report")},
    params={"max_triangles": int, "target_height_m": float, "max_texture_px": int},
    defaults={"max_triangles": 20000, "max_texture_px": 2048},
    title="Validate (prop-3d profile)",
    marks="validated",
    builtin=validate_prop,
    slot="check",
)
