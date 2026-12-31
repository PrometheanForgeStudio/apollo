"""ComfyUI's `LoadImageMask`, from a path: the `basic.load-image-mask` node."""

from __future__ import annotations

from hephaestus.licensing import CLASSIFICATIONS
from muse.workflow.catalog.shared import IMPORT
from hephaestus.workflow.node_type import NodeType


TYPE = "basic.load-image-mask"


NODE = NodeType(
    "source.import",
    "file-import",
    outputs={"mask": ("mask", "mask")},
    params={**IMPORT, "channel": str},
    defaults={"channel": "alpha"},
    required=("path",),
    title="LoadImageMask",
    choices={"licence": CLASSIFICATIONS, "channel": ("alpha", "red", "green", "blue")},
)
