"""Model from a file: the `file.mesh` node."""

from __future__ import annotations

from tools.core.licensing import CLASSIFICATIONS
from tools.core.workflow.catalog.shared import IMPORT
from tools.core.workflow.node_type import NodeType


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
