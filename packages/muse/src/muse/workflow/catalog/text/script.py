"""Save the change script: the `text.script` node."""

from __future__ import annotations

from muse.pipelines.steps.change import change_script
from hephaestus.workflow.node_type import NodeType


TYPE = "text.script"


NODE = NodeType(
    outputs={"script": ("script", "script")},
    params={"script": str},
    required=("script",),
    title="Save the change script",
    marks="generated",
    builtin=change_script,
    gates=("none",),
    lines=("script",),
    stage_name="script",
)
