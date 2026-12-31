"""Model from a file: the `file.mesh` node."""

from __future__ import annotations

from hephaestus.licensing import CLASSIFICATIONS
from muse.workflow.catalog.shared import IMPORT
from hephaestus.workflow.node_type import NodeType


TYPE = "file.mesh"


NODE = NodeType(
    "source.import",
    "file-import",
    outputs={"mesh": ("mesh", "source")},
    params=IMPORT,
    required=("path",),
    title="Model from a file",
    marks="generated",
    choices={"licence": CLASSIFICATIONS},
)
