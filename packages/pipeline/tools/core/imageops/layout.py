"""Pictures placed by numbers: joined, cut out, pasted."""

from __future__ import annotations

from pathlib import Path

from tools.core.imageops.base import (Image, ImageChops, ImageDraw, ImageFilter, Operation, open_rgba, save,
                                      save_json, within)


def concat(inputs: dict[str, Path], params: dict, out: Path) -> dict[str, Path]:
    """Side by side or stacked, in the order of their numbers, each centred across."""
    if not inputs:
        raise ValueError("connect at least one picture")
    pictures = [open_rgba(inputs[k]) for k in sorted(inputs, key=lambda k: int(k.rsplit("_", 1)[1]))]
    gap = within(params["gap"], 0, 1024, "gap")
    across = params["direction"] == "horizontal"
    length = sum(p.width if across else p.height for p in pictures) + gap * (len(pictures) - 1)
    breadth = max(p.height if across else p.width for p in pictures)
    size = (length, breadth) if across else (breadth, length)
    if max(size) > 8192:
        raise ValueError("the joined picture would be larger than 8192 pixels a side")
    made, at = Image.new("RGBA", size, (0, 0, 0, 0)), 0
    for p in pictures:
        made.paste(p, (at, (breadth - p.height) // 2) if across else ((breadth - p.width) // 2, at))
        at += (p.width if across else p.height) + gap
    return {"image": save(made, out, "image")}


def crop(inputs: dict[str, Path], params: dict, out: Path) -> dict[str, Path]:
    """A rectangle of the picture; a width or height of 0 runs to the edge. The region it writes is
    the one `mask.stitch` reads, so the cut can be put back."""
    im = open_rgba(inputs["image"])
    x = within(params["x"], 0, im.width - 1, "x")
    y = within(params["y"], 0, im.height - 1, "y")
    w = within(params["width"], 0, 8192, "width") or im.width - x
    h = within(params["height"], 0, 8192, "height") or im.height - y
    w, h = min(w, im.width - x), min(h, im.height - y)
    region = {"x": x, "y": y, "w": w, "h": h, "of": list(im.size)}
    return {"image": save(im.crop((x, y, x + w, y + h)), out, "image"), "region": save_json(region, out, "region")}


def paste(inputs: dict[str, Path], params: dict, out: Path) -> dict[str, Path]:
    """The patch over the picture with its top left at x, y; what falls outside is left off."""
    im, patch = open_rgba(inputs["image"]), open_rgba(inputs["patch"])
    at = (within(params["x"], -8192, 8192, "x"), within(params["y"], -8192, 8192, "y"))
    feather = within(params["feather"], 0, 256, "feather")
    if feather:
        soft = Image.new("L", patch.size, 0)
        if min(patch.size) > 2 * feather:
            ImageDraw.Draw(soft).rectangle(
                (feather, feather, patch.width - 1 - feather, patch.height - 1 - feather), fill=255)
        soft = soft.filter(ImageFilter.GaussianBlur(feather / 2))
        patch.putalpha(ImageChops.multiply(patch.getchannel("A"), soft))
    layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
    layer.paste(patch, at)
    return {"image": save(Image.alpha_composite(im, layer), out, "image")}


OPERATIONS = (
    Operation("image.concat", "Join pictures", {"image_1": "image.png"}, {"image": "image.png"}, concat),
    Operation("image.crop", "Crop by numbers", {"image": "image.png"},
              {"image": "image.png", "region": "report.json"}, crop),
    Operation("image.paste", "Paste at a place", {"image": "image.png", "patch": "image.png"},
              {"image": "image.png"}, paste),
)
