"""Draw a picture written as SVG: the `image.from-svg` node."""

from __future__ import annotations

from tools.core.pipelines.steps.drawing import LICENCES, draw_svg
from tools.core.workflow.node_type import NodeType


TYPE = "image.from-svg"


NODE = NodeType(
    outputs={"image": ("image", "drawing"), "svg": ("svg", "vector"), "report": ("drawing-report", "report")},
    params={"svg": str, "scale": float, "licence": str, "licence_note": str},
    defaults={"scale": 1.0, "licence": "unknown", "licence_note": ""},
    required=("svg",),
    title="Draw from SVG",
    choices={"licence": LICENCES},
    lines=("svg",),
    marks="generated",
    timeout_s=120,
    builtin=draw_svg,
)
