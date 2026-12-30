"""Save as FBX, STL or USDZ: the `mesh.convert` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "mesh.convert"


NODE = NodeType(
    "mesh.convert",
    "blender-mesh-tools",
    inputs={"mesh": "mesh"},
    outputs={"file": ("mesh-file", "file"), "report": ("report", "report")},
    params={"format": str},
    defaults={"format": "fbx"},
    choices={"format": ("fbx", "stl", "usdz")},
    title="Save as FBX, STL or USDZ",
    marks="processed",
    timeout_s=900,
)
