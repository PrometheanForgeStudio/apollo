"""Everyday filters. `amount` runs from 0 to 1; for brightness, contrast, saturation and gamma 0.5
leaves the picture as it is. Transparency is kept."""

from __future__ import annotations

import random
from pathlib import Path

from tools.core.imageops.base import Image, ImageChops, ImageDraw, ImageFilter, Operation, open_rgba, save


def _enhance(kind: str, im, amount: float):
    from PIL import ImageEnhance  # type: ignore

    return getattr(ImageEnhance, kind)(im).enhance(amount * 2)


def _ops():
    from PIL import ImageOps  # type: ignore

    return ImageOps


def _noise(im, amount: float, seed: int):
    w, h = im.size
    grain = Image.frombytes("L", im.size, random.Random(seed).randbytes(w * h))
    grain = grain.point(lambda v: round(128 + (v - 128) * amount)).convert("RGB")
    return ImageChops.add(im, grain, 1.0, -128)


def _sepia(im, amount: float):
    toned = _ops().colorize(im.convert("L"), black="#000000", white="#fff0d0", mid="#a5825f")
    return Image.blend(im, toned, amount)


def _vignette(im, amount: float):
    w, h = im.size
    shade = Image.new("L", im.size, round(255 * (1 - amount)))
    ImageDraw.Draw(shade).ellipse((w * 0.05, h * 0.05, w * 0.95, h * 0.95), fill=255)
    shade = shade.filter(ImageFilter.GaussianBlur(min(w, h) * 0.15))
    return ImageChops.multiply(im, shade.convert("RGB"))


def _pixelate(im, amount: float):
    block = 1 + round(amount * 31)
    small = im.resize((max(1, im.width // block), max(1, im.height // block)), Image.BOX)
    return small.resize(im.size, Image.NEAREST)


FILTERS = {
    "gaussian-blur": lambda im, a, s: im.filter(ImageFilter.GaussianBlur(a * 16)),
    "median-blur": lambda im, a, s: im.filter(ImageFilter.MedianFilter(3 + 2 * round(a * 4))),
    "sharpen": lambda im, a, s: _enhance("Sharpness", im, 0.5 + a * 2),
    "unsharp-mask": lambda im, a, s: im.filter(ImageFilter.UnsharpMask(2, round(a * 300), 2)),
    "emboss": lambda im, a, s: Image.blend(im, im.filter(ImageFilter.EMBOSS), a),
    "brightness": lambda im, a, s: _enhance("Brightness", im, a),
    "contrast": lambda im, a, s: _enhance("Contrast", im, a),
    "saturation": lambda im, a, s: _enhance("Color", im, a),
    "gamma": lambda im, a, s: im.point(lambda v: round(255 * (v / 255) ** (4 ** (0.5 - a)))),
    "auto-contrast": lambda im, a, s: _ops().autocontrast(im, cutoff=a * 5),
    "equalize": lambda im, a, s: _ops().equalize(im),
    "grayscale": lambda im, a, s: Image.blend(im, im.convert("L").convert("RGB"), a),
    "sepia": lambda im, a, s: _sepia(im, a),
    "invert": lambda im, a, s: ImageChops.invert(im),
    "posterize": lambda im, a, s: _ops().posterize(im, 1 + round((1 - a) * 7)),
    "solarize": lambda im, a, s: _ops().solarize(im, round(a * 255)),
    "pixelate": lambda im, a, s: _pixelate(im, a),
    "noise": lambda im, a, s: _noise(im, a, s),
    "vignette": lambda im, a, s: _vignette(im, a),
}


def apply_filter(inputs: dict[str, Path], params: dict, out: Path) -> dict[str, Path]:
    im = open_rgba(inputs["image"])
    amount = params["amount"]
    if not 0 <= amount <= 1:
        raise ValueError("amount must be from 0 to 1")
    run = FILTERS.get(params["filter"])
    if run is None:
        raise ValueError(f"filter is one of {', '.join(FILTERS)}")
    made = run(im.convert("RGB"), amount, params.get("seed") or 0).convert("RGBA")
    made.putalpha(im.getchannel("A"))
    return {"image": save(made, out, "image")}


OPERATIONS = (
    Operation("image.filter", "Filter a picture", {"image": "image.png"}, {"image": "image.png"}, apply_filter),
)
