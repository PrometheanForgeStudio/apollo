"""Turn it to face forward: the `mesh.turn` node."""

from __future__ import annotations

from tools.core.pipelines.steps.face_front import face_front
from tools.core.workflow.node_type import NodeType


TYPE = "mesh.turn"


NODE = NodeType(
    inputs={"mesh": "mesh"},
    outputs={"mesh": ("mesh", "mesh")},
    params={"degrees": float, "square": bool},
    defaults={"degrees": 0, "square": False},
    title="Turn it to face forward",
    marks="generated",
    builtin=face_front,
)
