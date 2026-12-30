"""Normal maps: between the OpenGL and DirectX conventions, and estimated from a height map."""

from __future__ import annotations

from pathlib import Path

from tools.core.imageops.base import Image, ImageChops, Operation, open_rgba, save

# The estimate is a loop over every pixel.
SIDE = 4096


def _flip_green(im):
    bands = list(im.split())
    bands[1] = ImageChops.invert(bands[1])
    return Image.merge(im.mode, bands)


def convert(inputs: dict[str, Path], params: dict, out: Path) -> dict[str, Path]:
    """The two conventions differ in which way green points, so one flip goes either way."""
    return {"image": save(_flip_green(open_rgba(inputs["image"])), out, "image")}


def from_height(inputs: dict[str, Path], params: dict, out: Path) -> dict[str, Path]:
    from tools.core import surfaces  # needs Pillow to import

    height = open_rgba(inputs["image"]).convert("L")
    if max(height.size) > SIDE:
        raise ValueError(f"the height map is at most {SIDE} pixels a side")
    strength = params["strength"]
    if not 0 < strength <= 20:
        raise ValueError("strength must be above 0 and at most 20")
    made = surfaces._normal(height, strength)  # OpenGL; the edges wrap, as a tiling texture's do
    if params["convention"] == "directx":
        made = _flip_green(made)
    return {"image": save(made, out, "image")}


OPERATIONS = (
    Operation("image.normal-convert", "Flip a normal map's green", {"image": "image.png"},
              {"image": "image.png"}, convert),
    Operation("image.normal-from-height", "Normal map from height", {"image": "image.png"},
              {"image": "image.png"}, from_height),
)
