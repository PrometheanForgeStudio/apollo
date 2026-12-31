"""Brush mask from a file: the `file.mask` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "file.mask"


NODE = NodeType(
    "source.import",
    "file-import",
    outputs={"mask": ("mask", "source")},
    params={"path": str},
    required=("path",),
    title="Brush mask from a file",
    fixed={"licence": "not-applicable", "licence_note": "brush mask", "made_in_apollo": True},
    own_file=True,
)
