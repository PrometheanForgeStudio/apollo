"""Turn pictures into game sprites: recover real pixels, trim, split a sheet or assemble drawn parts,
resize, limit colours, pad, pack an atlas, and trace SVG.

Runs in the AI venv (numpy, Pillow, SciPy, OpenCV). Writes one PNG per sprite, atlas.png, atlas.json
and report.json into --out; with --svg also one SVG per sprite and, where the sprites come from one
picture, assembled.svg with each as a group in its place. Nothing is downloaded.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

import palette
import pixelgrid

SOLID = 16                 # alpha above this is part of the picture, below it is haze
CRUMB = 0.02               # a piece under this share of the largest is a stray mark, not a sprite
MAX_SPRITES = 64


def box(mask: np.ndarray) -> tuple[int, int, int, int] | None:
    ys, xs = np.nonzero(mask)
    return (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1) if len(xs) else None


Box = tuple[int, int, int, int]


def cut(picture: Image.Image, mask: np.ndarray) -> tuple[Box, Image.Image] | None:
    """What `mask` holds of the picture, trimmed to it, with its place."""
    found = box(mask)
    if not found:
        return None
    x0, y0, x1, y1 = found
    part = np.asarray(picture)[y0:y1, x0:x1].copy()
    part[..., 3] = np.where(mask[y0:y1, x0:x1], part[..., 3], 0)     # no neighbour's corner
    return found, Image.fromarray(part, "RGBA")


def pieces(picture: Image.Image) -> list[tuple[Box, Image.Image]]:
    """Each separate item of a transparent picture, in reading order. Parts closer than 1% of the
    picture count as one item, so a spark or a dot over a letter stays with its owner."""
    solid = np.asarray(picture)[..., 3] > SOLID
    reach = max(1, round(max(picture.size) * 0.01))
    labels, count = ndimage.label(ndimage.binary_dilation(solid, iterations=reach))
    labels = np.where(solid, labels, 0)
    areas = ndimage.sum(solid, labels, range(1, count + 1)) if count else []
    found = [cut(picture, labels == i + 1) for i, a in enumerate(areas) if a >= CRUMB * max(areas)]
    if not found:
        return []
    # Reading order: items whose middles are within half a typical height share a row.
    half = float(np.median([b[3] - b[1] for b, _ in found])) / 2
    rows: list[list] = []
    for item in sorted(found, key=lambda f: (f[0][1] + f[0][3]) / 2):
        middle = (item[0][1] + item[0][3]) / 2
        if rows and middle - (rows[-1][0][0][1] + rows[-1][0][0][3]) / 2 <= half:
            rows[-1].append(item)
        else:
            rows.append([item])
    return [item for row in rows for item in sorted(row, key=lambda f: f[0][0])]


def assembled(placement: Path) -> tuple[list[tuple[str, Box, Image.Image]], tuple[int, int], dict]:
    """The separately drawn parts, each turned and sized into its place on the whole picture (see
    place_parts.py): [(name, box, picture)], the whole picture's size, and each part's pivot."""
    data = json.loads(placement.read_text(encoding="utf-8"))
    width, height = data["canvas"]
    found, pivots = [], {}
    for part in data["parts"]:
        drawn = Image.open(placement.parent / part["image"]).convert("RGBA")
        k = part["size"] * max(width, height) / max(drawn.size)
        big = drawn.convert("RGBa").rotate(part["angle"], resample=Image.Resampling.BICUBIC, expand=True)
        big = big.crop(big.getbbox())
        sprite = big.resize((max(1, round(big.width * k)), max(1, round(big.height * k))),
                            Image.Resampling.LANCZOS).convert("RGBA")
        x, y = round(part["cx"] * width - sprite.width / 2), round(part["cy"] * height - sprite.height / 2)
        found.append((part["name"], (x, y, x + sprite.width, y + sprite.height), sprite))
        pivots[part["name"]] = part.get("pivot")
    return found, (width, height), pivots


def resize(sprite: Image.Image, longest: int, pixel: bool) -> Image.Image:
    """LONGEST side becomes `longest` px. Colour is weighted by alpha, so see-through pixels leave no
    fringe. Pixel art averages each block and then makes every pixel either solid or clear."""
    scale = longest / max(sprite.size)
    size = (max(1, round(sprite.width * scale)), max(1, round(sprite.height * scale)))
    out = sprite.convert("RGBa").resize(size, Image.Resampling.BOX if pixel else Image.Resampling.LANCZOS)
    out = out.convert("RGBA")
    if pixel:
        out.putalpha(out.getchannel("A").point(lambda a: 255 if a >= 128 else 0))
    return out


def limit_colours(sprites: list[Image.Image], colours: int) -> list[Image.Image]:
    """One palette for the whole set, from the pixels that show."""
    arrays = [np.asarray(s).copy() for s in sprites]
    shown = [a[..., 3] > 0 for a in arrays]
    seen = np.concatenate([a[m][:, :3] for a, m in zip(arrays, shown)])
    if not len(seen):
        return sprites
    numbers, chosen = palette.reduce(seen, colours)
    flat = chosen[numbers]
    at = 0
    for a, m in zip(arrays, shown):
        a[..., :3][m] = flat[at:at + int(m.sum())]
        at += int(m.sum())
    return [Image.fromarray(a, "RGBA") for a in arrays]


def pad(sprite: Image.Image, margin: int, square: bool) -> Image.Image:
    w, h = sprite.width + 2 * margin, sprite.height + 2 * margin
    if square:
        w = h = max(w, h)
    canvas = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    canvas.paste(sprite, ((w - sprite.width) // 2, (h - sprite.height) // 2))
    return canvas


def atlas(sprites: list[Image.Image], names: list[str]) -> tuple[Image.Image, list[dict]]:
    """A grid of equal cells, as near square as the count allows."""
    cw, ch = max(s.width for s in sprites), max(s.height for s in sprites)
    cols = math.ceil(math.sqrt(len(sprites)))
    sheet = Image.new("RGBA", (cw * cols, ch * math.ceil(len(sprites) / cols)), (0, 0, 0, 0))
    frames = []
    for n, (name, s) in enumerate(zip(names, sprites)):
        x, y = cw * (n % cols), ch * (n // cols)
        sheet.paste(s, (x, y))
        frames.append({"name": name, "x": x, "y": y, "w": s.width, "h": s.height})
    return sheet, frames


def measure(name: str, sprite: Image.Image) -> dict:
    a = np.asarray(sprite)
    shown = a[..., 3] > 0
    return {"name": name, "width": sprite.width, "height": sprite.height,
            "colours": int(len(np.unique(a[shown][:, :3], axis=0))) if shown.any() else 0,
            "shown_share": round(float(shown.mean()), 4), "clear_share": round(float((~shown).mean()), 4)}


def real_pixels(picture: Image.Image, size: int | None, block: float | None,
                lattice: int | None = None) -> tuple[Image.Image, dict | None]:
    """The picture at one pixel per painted block. Where it shows no grid, it is shrunk to `size`
    later instead, and that needs a size."""
    rgba = np.asarray(picture)
    grid = pixelgrid.lattice(rgba, lattice) if lattice else pixelgrid.find(rgba, block)
    if grid is None:
        if not size:
            raise ValueError("no pixel grid was found in the picture: give the block size you see, "
                             "or a size to shrink it to")
        return picture, None
    real = Image.fromarray(pixelgrid.snap(rgba, grid), "RGBA")
    return real, {k: grid[k] for k in ("pitch_x", "pitch_y", "drifting")}


def make(pictures: list[Image.Image], *, transparent: bool, split: bool, size: int | None, pixel: bool,
         colours: int | None, margin: int, square: bool, block: float | None = None, lattice: int | None = None,
         placement: Path | None = None) -> dict:
    """{"names", "sprites", "places", "pivots", "grids", "canvas"}: places are where each sprite's
    top left sits in the source picture (None when they come from different pictures), canvas its
    size, and pivots the point each sprite turns about, from its own top left."""
    found: list[tuple[str | None, Box, Image.Image]] = []
    grids: list[dict | None] = []
    canvas = (0, 0)
    joints: dict = {}
    if placement:
        found, canvas, joints = assembled(placement)
    for picture in pictures:
        picture, grid = real_pixels(picture.convert("RGBA"), size, block, lattice) if pixel else (picture.convert("RGBA"), None)
        grids.append(grid)
        canvas = picture.size
        if split:
            found += [(None, *item) for item in pieces(picture)]
        elif transparent:
            item = cut(picture, np.asarray(picture)[..., 3] > SOLID)
            found += [(None, *item)] if item else []
        else:
            found.append((None, (0, 0, *picture.size), picture))
    if not found:
        raise ValueError("nothing is left in the picture after removing its background")
    if len(found) > MAX_SPRITES:
        raise ValueError(f"the picture splits into {len(found)} pieces, more than {MAX_SPRITES}: is it one item?")
    names = [name or f"sprite_{n:02d}" for n, (name, _, _) in enumerate(found, 1)]
    boxes = [b for _, b, _ in found]
    sprites = [s for _, _, s in found]
    places = [(b[0], b[1]) for b in boxes] if placement or len(pictures) == 1 else None
    # Real pixels are already their size; shrinking them again would blur the grid just recovered.
    if size and not any(grids):
        if placement:      # one scale for all, or the parts no longer fit each other
            k = size / max(max(b[2] for b in boxes) - min(b[0] for b in boxes),
                           max(b[3] for b in boxes) - min(b[1] for b in boxes))
            sprites = [resize(s, max(1, round(max(s.size) * k)), pixel) for s in sprites]
        else:
            k = 1.0 if len(sprites) > 1 else size / max(sprites[0].size)
            sprites = [resize(s, size, pixel) for s in sprites]
        places = [(round(x * k), round(y * k)) for x, y in places] if places and (placement or len(sprites) == 1) else None
        canvas = (round(canvas[0] * k), round(canvas[1] * k))
    if colours:
        sprites = limit_colours(sprites, colours)
    padded = [pad(s, margin, square) for s in sprites]
    if places:
        places = [(x - (p.width - s.width) // 2, y - (p.height - s.height) // 2)
                  for (x, y), s, p in zip(places, sprites, padded)]
    # A marked pivot (the joint) is a share of the whole picture; without one a part turns about its middle.
    pivots = []
    for n, (name, sprite) in enumerate(zip(names, padded)):
        joint = joints.get(name)
        pivots.append((round(joint[0] * canvas[0] - places[n][0], 1), round(joint[1] * canvas[1] - places[n][1], 1))
                      if joint and places else (sprite.width / 2, sprite.height / 2))
    return {"names": names, "sprites": padded, "places": places, "pivots": pivots, "grids": grids, "canvas": canvas}


def write_svg(out: Path, made: dict, colours: int | None, pixel: bool) -> None:
    import svg
    groups = []
    for n, (name, sprite) in enumerate(zip(made["names"], made["sprites"])):
        body = svg.shapes(sprite, colours, pixel)
        (out / f"{name}.svg").write_text(svg.document(sprite.width, sprite.height, body, pixel), encoding="utf-8")
        if made["places"]:
            x, y = made["places"][n]
            groups.append(svg.group(name, x, y, made["pivots"][n], body))
    if len(groups) > 1:
        (out / "assembled.svg").write_text(svg.document(*made["canvas"], "".join(groups), pixel), encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("pictures", nargs="*", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--transparent", action="store_true")
    ap.add_argument("--split", action="store_true")
    ap.add_argument("--size", type=int)
    ap.add_argument("--pixel", action="store_true")
    ap.add_argument("--colours", type=int)
    ap.add_argument("--lattice", type=int, help="the pictures are on an exact grid of this many pixels")
    ap.add_argument("--block", type=float, help="source pixels per pixel of pixel art, when you know it")
    ap.add_argument("--padding", type=int, default=0)
    ap.add_argument("--square", action="store_true")
    ap.add_argument("--placement", type=Path, help="placement.json of separately drawn parts")
    ap.add_argument("--svg", action="store_true")
    args = ap.parse_args()
    try:
        made = make([Image.open(p) for p in args.pictures], transparent=args.transparent, split=args.split,
                    size=args.size, pixel=args.pixel, colours=args.colours, margin=args.padding,
                    square=args.square, block=args.block, lattice=args.lattice, placement=args.placement)
    except ValueError as e:
        print(f"SPRITE_ERROR {e}")
        return 2
    args.out.mkdir(parents=True, exist_ok=True)
    measures = []
    for name, s in zip(made["names"], made["sprites"]):
        s.save(args.out / f"{name}.png")
        measures.append(measure(name, s))
    sheet, frames = atlas(made["sprites"], made["names"])
    for frame, (x, y) in zip(frames, made["pivots"]):
        frame["pivot_x"], frame["pivot_y"] = x, y
    if made["places"]:
        for frame, (x, y) in zip(frames, made["places"]):
            frame["source_x"], frame["source_y"] = x, y
    sheet.save(args.out / "atlas.png")
    (args.out / "atlas.json").write_text(json.dumps(
        {"atlas": "atlas.png", "size": list(sheet.size), "frames": frames}, indent=2), encoding="utf-8")
    if args.svg:
        write_svg(args.out, made, args.colours, args.pixel)
    (args.out / "report.json").write_text(json.dumps(
        {"sprites": measures, "grids": made["grids"] if args.pixel else []}, indent=2), encoding="utf-8")
    print(f"{len(made['sprites'])} sprite(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
