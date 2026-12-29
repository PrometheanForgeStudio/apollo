"""Take the model of a version to repaint: the `version.skin-base` node."""

from __future__ import annotations

from tools.core.pipelines.steps.skin import skin_base
from tools.core.workflow.node_type import NodeType


TYPE = "version.skin-base"


NODE = NodeType(
    outputs={
        "mesh": ("mesh", "mesh"),
        "report": ("report", "report"),
        "final": ("mesh", "final"),
        "final_report": ("report", "final_report"),
        "shape": ("shape", "shape"),
        "shape_info": ("report", "shape_info"),
        "input": ("image", "input"),
        "input_back": ("image", "input_back"),
    },
    params={"version": str, "back": bool},
    defaults={"back": False},
    required=("version",),
    title="Take the model of a version to repaint",
    marks="generated",
    builtin=skin_base,
)
