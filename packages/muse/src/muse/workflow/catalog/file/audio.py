"""Sound from a file: the `file.audio` node."""

from __future__ import annotations

from hephaestus.licensing import CLASSIFICATIONS
from muse.workflow.catalog.shared import IMPORT
from hephaestus.workflow.node_type import NodeType


TYPE = "file.audio"


NODE = NodeType(
    "source.import",
    "file-import",
    outputs={"audio": ("audio", "source")},
    params=IMPORT,
    required=("path",),
    title="Sound from a file",
    marks="generated",
    choices={"licence": CLASSIFICATIONS},
)
