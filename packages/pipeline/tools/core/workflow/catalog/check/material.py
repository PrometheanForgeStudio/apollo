"""Check the maps: the `check.material` node."""

from __future__ import annotations

from tools.core.surface_pipelines import check_maps
from tools.core.workflow.node_type import NodeType


TYPE = "check.material"


NODE = NodeType(
    inputs={"layout": "material"},
    outputs={"report": ("surface-check", "report")},
    title="Check the maps",
    marks="validated",
    builtin=check_maps,
    slot="check",
)
