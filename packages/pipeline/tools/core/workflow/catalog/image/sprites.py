"""Make the sprites: the `image.sprites` node."""

from __future__ import annotations

from tools.core.workflow.catalog.shared import NUMBERED
from tools.core.workflow.node_type import NodeType


TYPE = "image.sprites"


NODE = NodeType(
    "image.sprites",
    "sprite-process",
    inputs={"placement": "placement"},
    optional_inputs=("placement",),
    outputs={"atlas": ("image", "atlas"), "atlas_map": ("json", "atlas_map"), "report": ("sprite-report", "report")},
    params={
        "transparent": bool,
        "split": bool,
        "size": int,
        "pixel": bool,
        "colours": int,
        "padding": int,
        "square": bool,
        "svg": bool,
        "block": float,
        "lattice": int,
    },
    defaults={
        "transparent": True,
        "split": False,
        "size": None,
        "pixel": False,
        "colours": None,
        "padding": 2,
        "square": False,
        "svg": False,
        "block": None,
        "lattice": None,
    },
    title="Make the sprites",
    marks="processed",
    timeout_s=900,
    many={"image_": ("image", NUMBERED)},
    fed_by="placement",
)
