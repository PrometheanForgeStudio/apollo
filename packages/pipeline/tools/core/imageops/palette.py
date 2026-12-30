"""Palettes: take one from a picture, draw a picture in one, swap colours."""

from __future__ import annotations

from pathlib import Path

from tools.core.imageops.base import Image, ImageChops, Operation, colour, matching, open_rgba, save, within


SWATCH = 16


def _colours_of(im: Image.Image, count: int) -> list[tuple[int, int, int]]:
    """Up to `count` colours that stand for the opaque pixels."""
    every = im.getcolors(im.width * im.height)
    opaque = [rgba[:3] for n, rgba in every if rgba[3] >= 128 for _ in range(n)]
    if not opaque:
        raise ValueError("the picture is fully transparent")
    strip = Image.new("RGB", (len(opaque), 1))
    strip.putdata(opaque)
    used = strip.getcolors(count)
    if used is None:  # more than asked for: group them
        strip = strip.quantize(colors=count, method=Image.Quantize.MEDIANCUT).convert("RGB")
        used = strip.getcolors(count)
    return [rgb for _, rgb in sorted(used, reverse=True)]


def extract(inputs: dict[str, Path], params: dict, out: Path) -> dict[str, Path]:
    colours = _colours_of(open_rgba(inputs["image"]), within(params["colours"], 2, 256, "colours"))
    swatches = Image.new("RGB", (SWATCH * len(colours), SWATCH))
    for i, rgb in enumerate(colours):
        swatches.paste(rgb, (i * SWATCH, 0, (i + 1) * SWATCH, SWATCH))
    return {"palette": save(swatches, out, "palette")}


def apply(inputs: dict[str, Path], params: dict, out: Path) -> dict[str, Path]:
    """Draw the picture with a palette's colours; with none given, with its own few."""
    im = open_rgba(inputs["image"])
    if "palette" in inputs:
        found = open_rgba(inputs["palette"]).convert("RGB").getcolors(256)
        if found is None:
            raise ValueError("a palette picture has at most 256 colours")
        colours = [rgb for _, rgb in found]
    else:
        colours = _colours_of(im, within(params["colours"], 2, 256, "colours"))
    table = Image.new("P", (1, 1))
    # Pillow's table has 256 places: the spare ones repeat a colour, not black.
    table.putpalette([c for rgb in colours + colours[:1] * (256 - len(colours)) for c in rgb])
    dither = Image.Dither.FLOYDSTEINBERG if params["dither"] else Image.Dither.NONE
    made = im.convert("RGB").quantize(palette=table, dither=dither).convert("RGBA")
    made.putalpha(im.getchannel("A"))
    return {"image": save(made, out, "image")}


def pairs(text: str) -> list[tuple]:
    found = []
    for line in str(text).replace(";", "\n").split("\n"):
        if line.strip():
            before, arrow, after = line.partition(">")
            if not arrow:
                raise ValueError(f"{line.strip()!r}: write a swap as #from > #to, one a line")
            found.append((colour(before), colour(after)))
    return found


def swap(inputs: dict[str, Path], params: dict, out: Path) -> dict[str, Path]:
    im = open_rgba(inputs["image"])
    tolerance = within(params["tolerance"], 0, 255, "tolerance")
    made, done = im.convert("RGB"), Image.new("L", im.size, 0)
    for before, after in pairs(params["swaps"]):
        # Matched against the picture as it came, so that one swap does not feed the next.
        where = ImageChops.subtract(matching(im, before, tolerance), done)
        made.paste(after, mask=where)
        done = ImageChops.lighter(done, where)
    made = made.convert("RGBA")
    made.putalpha(im.getchannel("A"))
    return {"image": save(made, out, "image")}


OPERATIONS = (
    Operation("image.palette.extract", "Take a palette from a picture",
              {"image": "image.png"}, {"palette": "image.png"}, extract),
    Operation("image.palette.apply", "Draw a picture with a palette",
              {"image": "image.png", "palette": "image.png"}, {"image": "image.png"}, apply),
    Operation("image.palette.swap", "Swap colours",
              {"image": "image.png"}, {"image": "image.png"}, swap),
)
