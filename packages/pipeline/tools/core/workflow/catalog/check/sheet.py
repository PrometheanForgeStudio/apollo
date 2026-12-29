"""Validate each prop: the `check.sheet` node."""

from __future__ import annotations

from tools.core.pipelines.steps.validate_sheet import validate_sheet
from tools.core.workflow.node_type import NodeType


TYPE = "check.sheet"


NODE = NodeType(
    inputs={"report": "sheet-report"},
    outputs={"report": ("sheet-check", "report")},
    params={"max_triangles": int, "max_texture_px": int},
    defaults={"max_triangles": 5000, "max_texture_px": 2048},
    title="Validate each prop",
    marks="validated",
    builtin=validate_sheet,
    slot="check",
)
