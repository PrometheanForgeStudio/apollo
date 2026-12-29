"""Take the body and head of a version: the `version.graft-parts` node."""

from __future__ import annotations

from tools.core.pipelines.steps.graft import graft_base
from tools.core.workflow.node_type import NodeType


TYPE = "version.graft-parts"


NODE = NodeType(
    outputs={
        "body": ("mesh", "body"),
        "rig": ("mesh", "rig"),
        "cutout": ("image", "cutout"),
        "head": ("mesh", "head"),
        "head_cutout": ("image", "head_cutout"),
        "crop": ("crop-report", "crop"),
    },
    params={"version": str},
    required=("version",),
    title="Take the body and head of a version",
    marks="generated",
    builtin=graft_base,
)
