"""Take the model of a version to change: the `version.edit` node."""

from __future__ import annotations

from muse.pipelines.steps.change import change_base
from hephaestus.workflow.node_type import NodeType


TYPE = "version.edit"


NODE = NodeType(
    outputs={"mesh": ("mesh", "mesh")},
    params={"version": str},
    required=("version",),
    title="Take the model of a version to change",
    marks="generated",
    builtin=change_base,
)
