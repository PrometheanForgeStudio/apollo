"""Put the paint on the rigged model: the `rig.repaint` node."""

from __future__ import annotations

from tools.core.pipelines.steps.skin import skin_rig
from tools.core.workflow.catalog.shared import RIGGED
from tools.core.workflow.node_type import NodeType


TYPE = "rig.repaint"


NODE = NodeType(
    inputs={"final": "mesh", "report": "report", "colour": "image", "orm": "image"},
    optional_inputs=("colour", "orm"),
    outputs=RIGGED,
    title="Put the paint on the rigged model",
    marks="processed",
    builtin=skin_rig,
)
