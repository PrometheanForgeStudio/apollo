"""Take the mesh of a version: the `version.spot-base` node."""

from __future__ import annotations

from tools.core.pipelines.steps.reuse_version import reuse_version
from tools.core.workflow.node_type import NodeType


TYPE = "version.spot-base"


NODE = NodeType(
    outputs={"mesh": ("mesh", "mesh"), "report": ("report", "report"), "views": ("views", "views")},
    params={"version": str},
    required=("version",),
    title="Take the mesh of a version",
    marks="generated",
    builtin=reuse_version,
)
