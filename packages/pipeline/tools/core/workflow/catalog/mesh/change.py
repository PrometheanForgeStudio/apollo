"""Run the change script: the `mesh.change` node."""

from __future__ import annotations

from tools.core.workflow.catalog.shared import RIGGED
from tools.core.workflow.node_type import NodeType


TYPE = "mesh.change"


NODE = NodeType(
    "mesh.script",
    "blender-script",
    inputs={"mesh": "mesh", "script": "script"},
    optional_inputs=("mesh",),
    outputs=RIGGED,
    params={"textures": str},
    defaults={"textures": ""},
    title="Run the change script",
    marks="processed",
    timeout_s=900,
    gates=("before",),
    stage_name="change",
)
