"""Check the drawing: the `check.drawing` node."""

from __future__ import annotations

from tools.core.pipelines.steps.drawing import check_drawing
from tools.core.workflow.node_type import NodeType


TYPE = "check.drawing"


NODE = NodeType(
    inputs={"report": "drawing-report"},
    outputs={"report": ("drawing-check", "report")},
    params={"width": int, "height": int},
    defaults={"width": None, "height": None},
    title="Check the drawing",
    marks="validated",
    builtin=check_drawing,
    slot="check",
)
