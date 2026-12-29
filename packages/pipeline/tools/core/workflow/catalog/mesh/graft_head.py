"""Put the new head on the body: the `mesh.graft-head` node."""

from __future__ import annotations

from tools.core.workflow.catalog.shared import RIGGED
from tools.core.workflow.node_type import NodeType


TYPE = "mesh.graft-head"


NODE = NodeType(
    "mesh.graft-head",
    "head-graft",
    inputs={
        "body": "mesh",
        "rig": "mesh",
        "cutout": "image",
        "head": "mesh",
        "head_cutout": "image",
        "crop": "crop-report",
    },
    outputs=RIGGED,
    params={"neck_cut": float},
    title="Put the new head on the body",
    marks="generated",
    timeout_s=900,
    grafts_head=True,
)
