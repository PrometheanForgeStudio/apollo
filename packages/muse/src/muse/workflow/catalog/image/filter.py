"""Filter a picture: the `image.filter` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "image.filter"


NODE = NodeType(
    "image.filter",
    "2d",
    inputs={"image": "image"},
    outputs={"image": ("image", "image")},
    params={"filter": str, "amount": float, "seed": int, "seed_offset": int},
    defaults={"filter": "gaussian-blur", "amount": 0.5},
    choices={"filter": ("gaussian-blur", "median-blur", "sharpen", "unsharp-mask", "emboss", "brightness", "contrast",
                        "saturation", "gamma", "auto-contrast", "equalize", "grayscale", "sepia", "invert", "posterize",
                        "solarize", "pixelate", "noise", "vignette")},
    title="Filter a picture",
    marks="processed",
)
