"""Scale to a size: the `mesh.fit` node."""

from __future__ import annotations

from tools.core.workflow.catalog.shared import RIGGED
from tools.core.workflow.node_type import NodeType


TYPE = "mesh.fit"


NODE = NodeType(
    "mesh.fit",
    "blender-mesh-tools",
    inputs={"mesh": "mesh"},
    outputs=RIGGED,
    params={"width": float, "height": float, "depth": float, "keep_proportions": bool},
    defaults={"width": 0.0, "height": 1.0, "depth": 0.0, "keep_proportions": True},
    limits={n: (0, 10000) for n in ("width", "height", "depth")},
    title="Scale to a size",
    marks="processed",
    timeout_s=900,
)
