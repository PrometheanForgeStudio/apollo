"""Tiles: make a picture repeat, look at it repeated, and the edge tiles of a terrain."""

from __future__ import annotations

from pathlib import Path

from tools.core.imageops.base import Image, ImageDraw, Operation, open_rgba, save, save_json, within


# A tile's number says which neighbours are the same terrain.
NORTH, EAST, SOUTH, WEST = 1, 2, 4, 8


def seamless(inputs: dict[str, Path], params: dict, out: Path) -> dict[str, Path]:
    from tools.core import surfaces

    im = open_rgba(inputs["image"])
    made = surfaces.seamless(im)
    report = {"before": surfaces.seam(im), "after": surfaces.seam(made)}
    return {"image": save(made, out, "image"), "report": save_json(report, out, "seams")}


def repeat(inputs: dict[str, Path], params: dict, out: Path) -> dict[str, Path]:
    im = open_rgba(inputs["image"])
    times = within(params["times"], 2, 8, "times")
    made = Image.new("RGBA", (im.width * times, im.height * times))
    for x in range(times):
        for y in range(times):
            made.paste(im, (x * im.width, y * im.height))
    return {"image": save(made, out, "image")}


def edges(inputs: dict[str, Path], params: dict, out: Path) -> dict[str, Path]:
    """The 16 tiles of one terrain against another, by which of the four neighbours are the same."""
    size = within(params["tile_size"], 8, 1024, "tile_size")
    border = within(params["border"] or size // 4, 1, size // 2, "border")
    how = Image.NEAREST if params["pixel"] else Image.LANCZOS
    inner = open_rgba(inputs["image"]).resize((size, size), how)
    outer = open_rgba(inputs["outer"]).resize((size, size), how)
    atlas = Image.new("RGBA", (size * 4, size * 4), (0, 0, 0, 0))
    tiles = []
    strips = ((NORTH, (0, 0, size, border)), (EAST, (size - border, 0, size, size)),
              (SOUTH, (0, size - border, size, size)), (WEST, (0, 0, border, size)))
    for number in range(16):
        other = Image.new("L", (size, size), 0)
        draw = ImageDraw.Draw(other)
        for side, (left, top, right, bottom) in strips:
            if not number & side:
                draw.rectangle((left, top, right - 1, bottom - 1), fill=255)
        x, y = number % 4 * size, number // 4 * size
        atlas.paste(Image.composite(outer, inner, other), (x, y))
        tiles.append({"x": x, "y": y, "same": [name for name, bit in
                                               (("north", 1), ("east", 2), ("south", 4), ("west", 8)) if number & bit]})
    layout = {"tile_size": size, "size": [size * 4, size * 4], "tiles": tiles}
    return {"sheet": save(atlas, out, "sheet"), "layout": save_json(layout, out, "layout")}


OPERATIONS = (
    Operation("tile.seamless", "Make a picture repeat",
              {"image": "image.png"}, {"image": "image.png", "report": "report.json"}, seamless),
    Operation("tile.preview", "See a tile repeated", {"image": "image.png"}, {"image": "image.png"}, repeat),
    Operation("tile.edges", "Make 16 edge tiles", {"image": "image.png", "outer": "image.png"},
              {"sheet": "image.png", "layout": "report.json"}, edges),
)
