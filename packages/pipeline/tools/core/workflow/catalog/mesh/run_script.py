"""Run a script given by a wire: the `mesh.run-script` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "mesh.run-script"


NODE = NodeType(
    "mesh.run-script",
    "blender-wired",
    inputs={"code": "text|string", "mesh": "mesh"},
    optional_inputs=("mesh",),
    outputs={"scene": ("blend", "scene"), "mesh": ("mesh", "mesh"), "report": ("report", "report")},
    title="Run a wired script",
    marks="generated",
    timeout_s=1800,
)
