"""Package the props: the `export.sheet` node."""

from __future__ import annotations

from tools.core.pipelines.steps.package_sheet import package_sheet
from tools.core.workflow.node_type import NodeType


TYPE = "export.sheet"


NODE = NodeType(
    inputs={"report": "sheet-check"},
    title="Package the props",
    marks="exported",
    builtin=package_sheet,
    gates=("none", "before"),
    slot="export",
)
