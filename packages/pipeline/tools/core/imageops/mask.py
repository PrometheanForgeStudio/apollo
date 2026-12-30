"""Masks, and working on the part of a picture one covers: cut it out, then put it back."""

from __future__ import annotations

import json
from pathlib import Path

from tools.core.imageops.base import (Image, ImageChops, ImageFilter, Operation, open_mask, open_rgba, save,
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


OPERATIONS = (
    Operation("mask.from-alpha", "Mask from transparency", {"image": "image.png"}, {"mask": "image.png"}, from_alpha),
    Operation("mask.adjust", "Grow, soften or invert a mask", {"mask": "image.png"}, {"mask": "image.png"}, adjust),
    Operation("mask.apply", "Cut a picture out with a mask",
              {"image": "image.png", "mask": "image.png"}, {"image": "image.png"}, apply),
    Operation("mask.crop", "Crop to a mask", {"image": "image.png", "mask": "image.png"},
              {"image": "image.png", "mask": "image.png", "region": "report.json"}, crop),
    Operation("mask.stitch", "Put a crop back", {"image": "image.png", "patch": "image.png",
                                                 "region": "report.json", "mask": "image.png"},
              {"image": "image.png"}, stitch),
)
