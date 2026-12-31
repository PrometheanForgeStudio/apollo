"""Report on a picture: the `image.report` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "image.report"


# A report only: the run goes on whatever it finds, so it is not a check that validates.
NODE = NodeType(
    "image.check.2d",
    "2d",
    inputs={"image": "image"},
    outputs={"report": ("report", "report")},
    title="Report on a picture",
)
