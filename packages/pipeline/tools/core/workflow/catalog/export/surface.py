"""Package: the `export.surface` node."""

from __future__ import annotations

from tools.core.surface_pipelines import package_surface
from tools.core.workflow.node_type import NodeType


TYPE = "export.surface"


NODE = NodeType(
    inputs={"report": "surface-check", "layout": "tileset|material"},
    title="Package",
    marks="exported",
    builtin=package_surface,
    gates=("none", "before"),
    slot="export",
)
