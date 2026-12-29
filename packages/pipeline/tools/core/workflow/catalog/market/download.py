"""Download the model: the `market.download` node."""

from __future__ import annotations

from tools.core.pipelines.steps.market import market_download
from tools.core.workflow.node_type import NodeType


TYPE = "market.download"


NODE = NodeType(
    inputs={"listing": "listing"},
    outputs={"mesh": ("mesh", "mesh")},
    title="Download the model",
    marks="generated",
    builtin=market_download,
    gates=("before",),
    stage_name="download",
)
