"""Measure the mesh: the `mesh.inspect` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "mesh.inspect"


NODE = NodeType(
    "mesh.inspect",
    "gltf-inspect",
    inputs={"mesh": "mesh"},
    outputs={"report": ("report", "report")},
    title="Measure the mesh",
    timeout_s=300,
)
