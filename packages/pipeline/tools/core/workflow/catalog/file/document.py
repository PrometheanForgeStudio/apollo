"""Document from a file: the `file.document` node."""

from __future__ import annotations

from tools.core.licensing import CLASSIFICATIONS
from tools.core.workflow.catalog.shared import IMPORT
from tools.core.workflow.node_type import NodeType


TYPE = "file.document"


NODE = NodeType(
    "source.import",
    "file-import",
    outputs={"document": ("document", "source")},
    params=IMPORT,
    required=("path",),
    title="Document from a file",
    choices={"licence": CLASSIFICATIONS},
)
