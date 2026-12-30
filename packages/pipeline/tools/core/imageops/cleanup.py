"""Cleaning up a drawn picture: key out a flat background, read true pixels, outline."""

from __future__ import annotations

from pathlib import Path

from tools.core.imageops.base import (Image, ImageChops, ImageDraw, ImageFilter, Operation, colour, matching,
                                      open_rgba, save, within)


def _corner(im: Image.Image) -> tuple[int, int, int]:
    w, h = im.size
    corners = [im.getpixel(p)[:3] for p in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1))]
    return max(corners, key=corners.count)


def _reached_from_the_edge(where: Image.Image) -> Image.Image:
    """Of the white pixels, those joined to the picture's edge."""
    # A margin that is all white joins every edge pixel, so one fill finds them all.
    framed = Image.new("L", (where.width + 2, where.height + 2), 255)
    framed.paste(where, (1, 1))
    ImageDraw.floodfill(framed, (0, 0), 128)
    return framed.crop((1, 1, where.width + 1, where.height + 1)).point(lambda v: 255 if v == 128 else 0)


def key(inputs: dict[str, Path], params: dict, out: Path) -> dict[str, Path]:
    im = open_rgba(inputs["image"])
    rgb = colour(params["colour"]) if params["colour"] else _corner(im)
    where = matching(im, rgb, within(params["tolerance"], 0, 255, "tolerance"))
    if params["edges_only"]:
        where = _reached_from_the_edge(where)
    alpha = ImageChops.subtract(im.getchannel("A"), where)
    im.putalpha(alpha)
    return {"image": save(im, out, "image"), "mask": save(alpha, out, "mask")}


def _block_of(im: Image.Image, limit: int = 32) -> int:
    """The largest square size the picture is evenly drawn in, or 1."""
    w, h = im.size
    for block in range(min(limit, w, h), 1, -1):
        if w % block or h % block:
            continue
        back = im.resize((w // block, h // block), Image.NEAREST).resize((w, h), Image.NEAREST)
        diff = ImageChops.difference(im, back)
        if max(high for _, high in diff.getextrema()) <= 8:  # the noise of a saved picture
            return block
    return 1


def snap(inputs: dict[str, Path], params: dict, out: Path) -> dict[str, Path]:
    im = open_rgba(inputs["image"])
    block = within(params["block"], 0, 256, "block") or _block_of(im)
    if block < 2:
        raise ValueError("no even pixel grid found: give the size of one art pixel as block")
    small = (max(1, round(im.width / block)), max(1, round(im.height / block)))
    return {"image": save(im.resize(small, Image.NEAREST), out, "image")}


def outline(inputs: dict[str, Path], params: dict, out: Path) -> dict[str, Path]:
    im = open_rgba(inputs["image"])
    thickness = within(params["thickness"], 1, 32, "thickness")
    framed = Image.new("RGBA", (im.width + 2 * thickness, im.height + 2 * thickness), (0, 0, 0, 0))
    framed.paste(im, (thickness, thickness))
    solid = framed.getchannel("A").point(lambda v: 255 if v >= 128 else 0)
    grown = solid
    for _ in range(thickness):
        grown = grown.filter(ImageFilter.MaxFilter(3))
    ring = Image.new("RGBA", framed.size, colour(params["colour"]) + (255,))
    ring.putalpha(ImageChops.subtract(grown, solid))
    return {"image": save(Image.alpha_composite(ring, framed), out, "image")}


OPERATIONS = (
    Operation("image.key", "Key out a flat background",
              {"image": "image.png"}, {"image": "image.png", "mask": "image.png"}, key),
    Operation("image.snap-pixels", "Read the true pixels of enlarged pixel art",
              {"image": "image.png"}, {"image": "image.png"}, snap),
    Operation("image.outline", "Outline a sprite", {"image": "image.png"}, {"image": "image.png"}, outline),
)
