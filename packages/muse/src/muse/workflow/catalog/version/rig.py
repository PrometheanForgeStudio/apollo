"""Take the rig of a version: the `version.rig` node."""

from __future__ import annotations

from muse.pipelines.steps.joints import joint_base
from muse.workflow.catalog.shared import RIGGED
from hephaestus.workflow.node_type import NodeType


TYPE = "version.rig"


NODE = NodeType(
    outputs=RIGGED,
    params={"version": str},
    required=("version",),
    title="Take the rig of a version",
    marks="processed",
    builtin=joint_base,
)
