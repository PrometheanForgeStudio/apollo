"""Rig the character: the `mesh.rig` node."""

from __future__ import annotations

from tools.core.workflow.catalog.shared import RIGGED
from tools.core.workflow.node_type import NodeType


TYPE = "mesh.rig"


NODE = NodeType(
    "mesh.rig",
    "blender-rigify",
    inputs={"mesh": "mesh"},
    outputs=RIGGED,
    params={"target_height_m": float, "skin": bool, "body": str, "allow_missing": str, "lids": str, "ears": str},
    defaults={"skin": True},
    title="Rig the character",
    marks="processed",
    timeout_s=1800,
    choices={"body": ("humanoid", "quadruped")},
)
