"""Bake the new paint: the `mesh.bake-paint` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "mesh.bake-paint"


NODE = NodeType(
    "mesh.bake-paint",
    "blender-repaint",
    inputs={"mesh": "mesh", "report": "report", "paint": "mesh"},
    outputs={
        "mesh": ("mesh", "mesh"),
        "report": ("report", "report"),
        "colour": ("image", "colour"),
        "orm": ("image", "orm"),
    },
    title="Bake the new paint",
    marks="processed",
    timeout_s=1800,
)
