"""ComfyUI's `LoadImage`, from a path: the `basic.load-image` node."""

from __future__ import annotations

from tools.core.licensing import CLASSIFICATIONS
from tools.core.workflow.catalog.shared import IMPORT
from tools.core.workflow.node_type import NodeType


TYPE = "basic.load-image"


NODE = NodeType(
    "source.import",
    "file-import",
    outputs={"image": ("image", "source"), "mask": ("mask", "mask")},
    params=IMPORT,
    required=("path",),
    title="LoadImage",
    choices={"licence": CLASSIFICATIONS},
    fixed={"channel": "alpha"},
    flat_is_generated=True,
)
