"""Motion from a file: the `file.motion` node."""

from __future__ import annotations

from tools.core.licensing import CLASSIFICATIONS
from tools.core.workflow.catalog.shared import IMPORT
from tools.core.workflow.node_type import NodeType


TYPE = "file.motion"


NODE = NodeType(
    "source.import",
    "file-import",
    outputs={"motion": ("motion", "source")},
    params={**IMPORT, "as": str},
    fixed={"as": "motion"},
    required=("path",),
    title="Motion from a file",
    choices={"licence": CLASSIFICATIONS},
)
