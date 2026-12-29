"""Copy the model: the `mesh.copy` node."""

from __future__ import annotations

from tools.core.pipelines.steps.copy_model import copy_model
from tools.core.workflow.node_type import NodeType


TYPE = "mesh.copy"


def check_output(nid, params, port):
    if port == "before" and not params.get("base_version"):
        return f"node {nid}: before needs base_version"
    return None


NODE = NodeType(
    outputs={"mesh": ("mesh", "mesh"), "before": ("mesh", "before")},
    params={"path": str, "from_asset": str, "from_version": str, "base_version": str},
    title="Copy the model",
    marks="generated",
    builtin=copy_model,
    check_output=check_output,
)
