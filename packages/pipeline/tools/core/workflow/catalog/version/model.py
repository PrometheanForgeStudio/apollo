"""Take the model of a version: the `version.model` node."""

from __future__ import annotations

from tools.core.pipelines.steps.rigged_version import rigged_version
from tools.core.workflow.node_type import NodeType


TYPE = "version.model"


NODE = NodeType(
    outputs={"mesh": ("mesh", "mesh")},
    params={"version": str, "rigged": str},
    required=("version",),
    title="Take the model of a version",
    marks="generated",
    builtin=rigged_version,
    choices={"rigged": ("humanoid", "quadruped")},
)
