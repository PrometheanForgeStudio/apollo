"""Check the model: the `check.model` node."""

from __future__ import annotations

from tools.core.pipelines.steps.validate_prop import validate_prop
from tools.core.workflow.node_type import NodeType


TYPE = "check.model"


NODE = NodeType(
    inputs={"mesh": "mesh"},
    outputs={"report": ("report", "report")},
    params={"max_triangles": int, "max_texture_px": int},
    defaults={"max_texture_px": 2048},
    title="Check the model",
    marks="validated",
    builtin=validate_prop,
    fixed={"report_only": True},
    slot="check",
)
