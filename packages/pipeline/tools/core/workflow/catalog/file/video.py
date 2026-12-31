"""A video from a file: the `file.video` node."""

from __future__ import annotations

from tools.core.licensing import CLASSIFICATIONS
from tools.core.workflow.catalog.shared import IMPORT
from tools.core.workflow.node_type import NodeType


TYPE = "file.video"


NODE = NodeType(
    "source.import",
    "file-import",
    outputs={"video": ("video", "source")},
    params=IMPORT,
    required=("path",),
    title="Video from a file",
    marks="generated",
    choices={"licence": CLASSIFICATIONS},
)
