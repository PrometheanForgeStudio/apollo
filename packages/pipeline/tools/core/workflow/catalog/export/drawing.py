"""Package the drawing: the `export.drawing` node."""

from __future__ import annotations

from tools.core.pipelines.steps.package_drawing import package_drawing
from tools.core.workflow.node_type import NodeType


TYPE = "export.drawing"


NODE = NodeType(
    inputs={"report": "drawing-check", "image": "image"},
    title="Package the drawing",
    marks="exported",
    builtin=package_drawing,
    gates=("none", "before"),
    slot="export",
)
