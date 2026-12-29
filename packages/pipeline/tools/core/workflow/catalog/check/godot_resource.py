"""Check the Godot load: the `check.godot-resource` node."""

from __future__ import annotations

from tools.core.surface_pipelines import engine_verdict
from tools.core.workflow.node_type import NodeType


TYPE = "check.godot-resource"


NODE = NodeType(
    inputs={"engine": "godot-report", "layout": "tileset|material"},
    outputs={"report": ("report", "report")},
    title="Check the Godot load",
    marks="engine-verified",
    optional=True,
    builtin=engine_verdict,
    engine_step=True,
)
