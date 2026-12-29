"""Build script: the `mesh.build` node."""

from __future__ import annotations

from tools.core import build_scripts
from tools.core.workflow.node_type import NodeType


TYPE = "mesh.build"


NODE = NodeType(
    "mesh.build",
    "blender-build",
    inputs={"scene": "blend", "mesh": "mesh"},
    optional_inputs=("scene", "mesh"),
    outputs={"scene": ("blend", "scene"), "mesh": ("mesh", "mesh"), "report": ("report", "report")},
    params={"script": str},
    required=("script",),
    title="Build script",
    marks="generated",
    timeout_s=1800,
    gates=("before",),
    lines=("script",),
    id_pattern=r"build(-[0-9]+)?",
    id_problem="a mesh.build node must be called 'build', 'build-2', …",
    script_limit=build_scripts.LIMIT,
)
