"""What an image operation is, and what its modules share. Pillow is optional: without it the
`2d` provider says it is not installed, and nothing here is run.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

try:  # Pillow is optional
    from PIL import Image, ImageChops, ImageColor, ImageDraw, ImageFilter  # type: ignore
except ImportError:  # pragma: no cover - PIL absent on some machines
    Image = ImageChops = ImageColor = ImageDraw = ImageFilter = None  # type: ignore


# Sprites and textures, not photographs: what a loop over pixels can still do in reasonable time.
MAX_SIDE = 8192


@dataclass(frozen=True)
class Operation:
    capability: str
    title: str
    inputs: dict[str, str]     # port -> artifact kind
    outputs: dict[str, str]
    run: Callable[[dict[str, Path], dict, Path], dict[str, Path]]


def open_rgba(path: Path) -> Image.Image:
    with Image.open(path) as im:
        if max(im.size) > MAX_SIDE:
            raise ValueError(f"{path.name} is larger than {MAX_SIDE} pixels a side")
        return im.convert("RGBA")


def open_mask(path: Path, size: tuple[int, int] | None = None) -> Image.Image:
    """A mask as grey levels: its alpha where it has any transparency, else its brightness."""
    im = open_rgba(path)
    alpha = im.getchannel("A")
    grey = alpha if alpha.getextrema()[0] < 255 else im.convert("L")
    return grey if size is None or grey.size == size else grey.resize(size, Image.NEAREST)


def save(im: Image.Image, out: Path, name: str) -> Path:
    if max(im.size) > MAX_SIDE:
        raise ValueError(f"the result would be larger than {MAX_SIDE} pixels a side")
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"{name}.png"
    im.save(path, "PNG")
    return path


def save_json(data: dict, out: Path, name: str) -> Path:
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"{name}.json"
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return path


def colour(text: str) -> tuple[int, int, int]:
    try:
        return ImageColor.getrgb(str(text).strip())[:3]
    except ValueError:
        raise ValueError(f"{text!r} is not a colour; write it as #rrggbb") from None


def matching(im: Image.Image, rgb: tuple[int, int, int], tolerance: int) -> Image.Image:
    """White where a pixel is within `tolerance` of `rgb` in every channel."""
    diff = ImageChops.difference(im.convert("RGB"), Image.new("RGB", im.size, rgb))
    r, g, b = diff.split()
    worst = ImageChops.lighter(ImageChops.lighter(r, g), b)
    return worst.point(lambda v: 255 if v <= tolerance else 0)


def within(value: int, low: int, high: int, name: str) -> int:
    if not low <= value <= high:
        raise ValueError(f"{name} must be from {low} to {high}")
    return value
