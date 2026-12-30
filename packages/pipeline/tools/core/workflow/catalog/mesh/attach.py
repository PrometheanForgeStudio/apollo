"""Put one model on another: the `mesh.attach` node."""

from __future__ import annotations

from tools.core.workflow.catalog.shared import RIGGED
from tools.core.workflow.node_type import NodeType


TYPE = "mesh.attach"


NODE = NodeType(
    "mesh.attach",
    "blender-mesh-tools",
    inputs={"mesh": "mesh", "part": "mesh"},
    outputs=RIGGED,
    # `across` and `along` are where on the side, from 0 to 1; `sink` is in metres.
    params={"side": str, "across": float, "along": float, "scale": float, "sink": float},
    defaults={"side": "top", "across": 0.5, "along": 0.5, "scale": 1.0, "sink": 0.0},
    choices={"side": ("top", "bottom", "front", "back", "left", "right")},
    limits={"across": (0, 1), "along": (0, 1), "scale": (0.001, 1000), "sink": (-10, 10)},
    title="Attach to a model",
    marks="processed",
    timeout_s=900,
)
