"""Masks, and working on the part of a picture one covers: cut it out, then put it back."""

from __future__ import annotations

import json
from pathlib import Path

from tools.core.imageops.base import (Image, ImageChops, ImageDraw, ImageFilter, Operation, open_mask, open_rgba, save,
                                      save_json, within)


def from_alpha(inputs: dict[str, Path], params: dict, out: Path) -> dict[str, Path]:
    return {"mask": save(open_rgba(inputs["image"]).getchannel("A"), out, "mask")}


def adjust(inputs: dict[str, Path], params: dict, out: Path) -> dict[str, Path]:
    mask = open_mask(inputs["mask"])
    grow = within(params["grow"], -64, 64, "grow")
    for _ in range(abs(grow)):
        mask = mask.filter(ImageFilter.MaxFilter(3) if grow > 0 else ImageFilter.MinFilter(3))
    blur = within(params["blur"], 0, 64, "blur")
    if blur:
        mask = mask.filter(ImageFilter.GaussianBlur(blur))
    if params["invert"]:
        mask = ImageChops.invert(mask)
    return {"mask": save(mask, out, "mask")}


def apply(inputs: dict[str, Path], params: dict, out: Path) -> dict[str, Path]:
    im = open_rgba(inputs["image"])
    im.putalpha(ImageChops.multiply(im.getchannel("A"), open_mask(inputs["mask"], im.size)))
    return {"image": save(im, out, "image")}


def _span(size: int, low: float, high: float) -> tuple[int, int]:
    return round(size * low), round(size * high)


def rect(inputs: dict[str, Path], params: dict, out: Path) -> dict[str, Path]:
    """A white rectangle on black the size of the picture; its edges as parts of the picture."""
    size = open_rgba(inputs["image"]).size
    left, top, right, bottom = (params[k] for k in ("left", "top", "right", "bottom"))
    if not (0 <= left < right <= 1 and 0 <= top < bottom <= 1):
        raise ValueError("left and top are below right and bottom, all from 0 to 1")
    (x0, x1), (y0, y1) = _span(size[0], left, right), _span(size[1], top, bottom)
    mask = Image.new("L", size, 0)
    mask.paste(255, (x0, y0, x1, y1))
    return {"mask": save(mask, out, "mask")}


def ellipse(inputs: dict[str, Path], params: dict, out: Path) -> dict[str, Path]:
    size = open_rgba(inputs["image"]).size
    x, y, rx, ry = (params[k] for k in ("x", "y", "radius_x", "radius_y"))
    if not (0 <= x <= 1 and 0 <= y <= 1 and 0 < rx <= 2 and 0 < ry <= 2):
        raise ValueError("the centre is from 0 to 1 and each radius above 0 and at most 2")
    mask = Image.new("L", size, 0)
    ImageDraw.Draw(mask).ellipse((*(round(v) for v in ((x - rx) * size[0], (y - ry) * size[1])),
                                  *(round(v) for v in ((x + rx) * size[0], (y + ry) * size[1]))), fill=255)
    return {"mask": save(mask, out, "mask")}


def threshold(inputs: dict[str, Path], params: dict, out: Path) -> dict[str, Path]:
    """White where the picture is brighter than the threshold."""
    level = params["threshold"]
    if not 0 <= level <= 255:
        raise ValueError("threshold must be from 0 to 255")
    grey = open_rgba(inputs["image"]).convert("L")
    return {"mask": save(grey.point(lambda v: 255 if v > level else 0), out, "mask")}


def crop(inputs: dict[str, Path], params: dict, out: Path) -> dict[str, Path]:
    im = open_rgba(inputs["image"])
    mask = open_mask(inputs["mask"], im.size)
    box = mask.getbbox()
    if box is None:
        raise ValueError("the mask is empty")
    pad = within(params["padding"], 0, 1024, "padding")
    box = (max(box[0] - pad, 0), max(box[1] - pad, 0), min(box[2] + pad, im.width), min(box[3] + pad, im.height))
    region = {"x": box[0], "y": box[1], "w": box[2] - box[0], "h": box[3] - box[1], "of": list(im.size)}
    return {"image": save(im.crop(box), out, "image"), "mask": save(mask.crop(box), out, "mask"),
            "region": save_json(region, out, "region")}


def stitch(inputs: dict[str, Path], params: dict, out: Path) -> dict[str, Path]:
    """Put a changed cut-out back where it was taken from; a mask says what of it to keep."""
    im = open_rgba(inputs["image"])
    try:
        region = json.loads(inputs["region"].read_text(encoding="utf-8"))
        x, y, w, h, of = region["x"], region["y"], region["w"], region["h"], region["of"]
    except (ValueError, KeyError, TypeError):
        raise ValueError("region is not one that cropping to a mask wrote") from None
    if list(im.size) != of:
        raise ValueError(f"the region was taken from a picture of {of[0]}x{of[1]}, not {im.width}x{im.height}")
    patch = open_rgba(inputs["patch"])
    if patch.size != (w, h):
        patch = patch.resize((w, h), Image.LANCZOS)
    if "mask" in inputs:
        patch = Image.composite(patch, im.crop((x, y, x + w, y + h)), open_mask(inputs["mask"], (w, h)))
    im.paste(patch, (x, y))
    return {"image": save(im, out, "image")}


def _rows(text: str, count: int, what: str) -> list[list[float]]:
    """One row of numbers to a line, separated by spaces or commas."""
    found = []
    for line in text.splitlines():
        if not line.strip():
            continue
        try:
            numbers = [float(v) for v in line.replace(",", " ").split()]
        except ValueError:
            numbers = []
        if len(numbers) != count or not all(0 <= v <= 1 for v in numbers):
            raise ValueError(f"{what}: each line is {count} numbers from 0 to 1, not {line.strip()!r}")
        found.append(numbers)
    return found


def draw(inputs: dict[str, Path], params: dict, out: Path) -> dict[str, Path]:
    """White where the boxes and points are, on black, the size of the picture."""
    width, height = open_rgba(inputs["image"]).size
    boxes, points = _rows(params["boxes"], 4, "boxes"), _rows(params["points"], 2, "points")
    if not boxes and not points:
        raise ValueError("give at least one box or point")
    radius = within(params["radius"], 0.0, 1.0, "radius") * max(width, height)
    mask = Image.new("L", (width, height), 0)
    pen = ImageDraw.Draw(mask)
    for left, top, right, bottom in boxes:
        if not (left < right and top < bottom):
            raise ValueError("a box's left and top are below its right and bottom")
        pen.rectangle((round(left * width), round(top * height), round(right * width) - 1,
                       round(bottom * height) - 1), fill=255)
    for x, y in points:
        pen.ellipse((x * width - radius, y * height - radius, x * width + radius, y * height + radius), fill=255)
    return {"mask": save(mask, out, "mask")}


OPERATIONS = (
    Operation("mask.draw", "Mask from boxes and points", {"image": "image.png"}, {"mask": "image.png"}, draw),
    Operation("mask.from-alpha", "Mask from transparency", {"image": "image.png"}, {"mask": "image.png"}, from_alpha),
    Operation("mask.rect", "Rectangle mask", {"image": "image.png"}, {"mask": "image.png"}, rect),
    Operation("mask.ellipse", "Ellipse mask", {"image": "image.png"}, {"mask": "image.png"}, ellipse),
    Operation("mask.threshold", "Mask from brightness", {"image": "image.png"}, {"mask": "image.png"}, threshold),
    Operation("mask.adjust", "Grow, soften or invert a mask", {"mask": "image.png"}, {"mask": "image.png"}, adjust),
    Operation("mask.apply", "Cut a picture out with a mask",
              {"image": "image.png", "mask": "image.png"}, {"image": "image.png"}, apply),
    Operation("mask.crop", "Crop to a mask", {"image": "image.png", "mask": "image.png"},
              {"image": "image.png", "mask": "image.png", "region": "report.json"}, crop),
    Operation("mask.stitch", "Put a crop back", {"image": "image.png", "patch": "image.png",
                                                 "region": "report.json", "mask": "image.png"},
              {"image": "image.png"}, stitch),
)
