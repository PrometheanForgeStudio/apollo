"""Picture from a file: the `file.picture` node."""

from __future__ import annotations

from tools.core.licensing import CLASSIFICATIONS
from tools.core.workflow.catalog.shared import IMPORT
from tools.core.workflow.node_type import NodeType


TYPE = "file.picture"


NODE = NodeType(
    "source.import",
    "file-import",
    outputs={"image": ("image", "source")},
    params=IMPORT,
    required=("path",),
    title="Picture from a file",
    choices={"licence": CLASSIFICATIONS},
    flat_is_generated=True,
)
