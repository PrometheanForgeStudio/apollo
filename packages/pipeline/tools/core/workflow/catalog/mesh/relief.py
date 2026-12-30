"""Relief from a picture: the `mesh.relief` node."""

from __future__ import annotations

from tools.core.workflow.catalog.shared import RIGGED
from tools.core.workflow.node_type import NodeType


TYPE = "mesh.relief"


NODE = NodeType(
    "mesh.relief",
    "blender-mesh-tools",
    inputs={"image": "image"},
    outputs=RIGGED,
    # Bright is high, unless inverted. Metres; `detail` is how many squares along the longer side.
    params={"width": float, "height": float, "base": float, "detail": int, "invert": bool},
    defaults={"width": 1.0, "height": 0.05, "base": 0.02, "detail": 256, "invert": False},
    limits={"width": (0.001, 1000), "height": (0.001, 100), "base": (0.001, 100), "detail": (8, 768)},
    title="Relief from a picture",
    marks="processed",
    timeout_s=900,
)
