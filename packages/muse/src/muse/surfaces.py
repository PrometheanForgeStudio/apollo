"""Tiles and materials: the pixel work, with Pillow only. No model is involved.

A material's normal, height and roughness maps are estimates from how bright the picture is. They
are not measured, and a dark stain reads as a hole.
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageChops, ImageFilter, ImageOps

MAX_TILES = 256
BLEND = 0.25
"""The share of each side given to hiding a seam."""


def _ramp(length: int) -> list[int]:
    """0 in the middle, 255 at both ends."""
    edge = max(1.0, length * BLEND)
    out = []
    for i in range(length):
        near = min(i, length - 1 - i)
        t = max(0.0, 1.0 - near / edge)
        out.append(round(255 * t * t * (3 - 2 * t)))
    return out


def seamless(im: Image.Image) -> Image.Image:
    """Make opposite edges meet: near each edge, fade into the picture shifted by half, whose own
    edges are what was the middle."""
    for horizontal in (True, False):
        w, h = im.size
        length = w if horizontal else h
        line = Image.new("L", (length, 1) if horizontal else (1, length))
        line.putdata(_ramp(length))
        shifted = ImageChops.offset(im, w // 2 if horizontal else 0, 0 if horizontal else h // 2)
        im = Image.composite(shifted, im, line.resize((w, h), Image.NEAREST))
    return im


def seam(im: Image.Image) -> dict:
    """How big the step across the wrap is, beside the steps inside the picture, for each direction.
    `clean` when the wrap is at most a quarter rougher than all but the roughest twentieth of them."""
    out = {}
    rgba = im.convert("RGBA")
    for name, dx, dy in (("left-right", 1, 0), ("top-bottom", 0, 1)):
        diff = ImageChops.difference(rgba, ImageChops.offset(rgba, dx, dy))
        bands = [b.resize((im.width, 1) if dx else (1, im.height), Image.BOX) for b in diff.split()]
        steps = [max(v) for v in zip(*(b.tobytes() for b in bands))]
        inner = sorted(steps[1:])
        typical = inner[min(len(inner) - 1, int(len(inner) * 0.95))]
        out[name] = {"jump": steps[0], "typical": typical, "clean": steps[0] <= typical * 1.25 + 2}
    return out


def _fit(im: Image.Image, size: int, pixel: bool) -> Image.Image:
    if im.size == (size, size):
        return im
    return ImageOps.fit(im, (size, size), Image.NEAREST if pixel else Image.LANCZOS)


def cut(sheet: Image.Image, cell: int) -> list[Image.Image]:
    """The sheet's cells, row by row. Fully see-through cells are not tiles."""
    sheet = sheet.convert("RGBA")
    if cell > min(sheet.size) or sheet.width % cell or sheet.height % cell:
        raise ValueError(f"the sheet is {sheet.width}x{sheet.height}: that does not divide into {cell} px cells")
    if (sheet.width // cell) * (sheet.height // cell) > MAX_TILES * 4:
        raise ValueError(f"the sheet has too many cells of {cell} px; a tileset holds up to {MAX_TILES} tiles")
    found = [sheet.crop((x, y, x + cell, y + cell))
             for y in range(0, sheet.height, cell) for x in range(0, sheet.width, cell)]
    return [c for c in found if c.getchannel("A").getextrema()[1] > 0]


def tileset(pictures: list[Path], size: int, cell: int | None, pixel: bool, join: bool, out: Path) -> dict:
    """atlas.png, tileset.tres and tiles.json. With `cell`, each picture is a sheet to cut; without,
    each picture is one tile. `join` makes every tile repeat without a seam."""
    tiles: list[Image.Image] = []
    for path in pictures:
        im = Image.open(path).convert("RGBA")
        tiles += cut(im, cell) if cell else [im]
    if not tiles or len(tiles) > MAX_TILES:
        raise ValueError(f"a tileset holds 1 to {MAX_TILES} tiles, not {len(tiles)}")
    tiles = [_fit(t, size, pixel) for t in tiles]
    if join:
        tiles = [seamless(t) for t in tiles]
    columns = next(n for n in range(1, len(tiles) + 1) if n * n >= len(tiles))
    rows = (len(tiles) + columns - 1) // columns
    atlas = Image.new("RGBA", (columns * size, rows * size), (0, 0, 0, 0))
    listed = []
    for n, tile in enumerate(tiles):
        x, y = n % columns, n // columns
        atlas.paste(tile, (x * size, y * size))
        listed.append({"at": [x, y], "shown": tile.getchannel("A").getextrema()[1] > 0,
                       "colours": len(tile.getcolors(maxcolors=size * size) or []), "seam": seam(tile)})
    out.mkdir(parents=True, exist_ok=True)
    atlas.save(out / "atlas.png")
    # The path is beside the file, so the pair works in whichever folder of a game it lands.
    cells = "".join(f"{t['at'][0]}:{t['at'][1]}/0 = 0\n" for t in listed)
    (out / "tileset.tres").write_text(
        '[gd_resource type="TileSet" load_steps=3 format=3]\n\n'
        '[ext_resource type="Texture2D" path="atlas.png" id="1"]\n\n'
        '[sub_resource type="TileSetAtlasSource" id="atlas"]\n'
        f'texture = ExtResource("1")\ntexture_region_size = Vector2i({size}, {size})\n{cells}\n'
        f'[resource]\ntile_size = Vector2i({size}, {size})\nsources/0 = SubResource("atlas")\n', "utf-8")
    return {"tile_size": size, "columns": columns, "rows": rows, "joined": join, "tiles": listed}


def _normal(height: Image.Image, strength: float) -> Image.Image:
    """OpenGL convention (green up), as Godot reads it. The picture wraps."""
    w, h = height.size
    px = height.tobytes()
    out = bytearray(w * h * 3)
    scale = strength * 4 / 255
    i = 0
    for y in range(h):
        row, up, down = y * w, ((y - 1) % h) * w, ((y + 1) % h) * w
        for x in range(w):
            nx = (px[row + (x - 1) % w] - px[row + (x + 1) % w]) * scale
            ny = (px[down + x] - px[up + x]) * scale
            length = (nx * nx + ny * ny + 1.0) ** 0.5
            out[i] = round((nx / length + 1) * 127.5)
            out[i + 1] = round((ny / length + 1) * 127.5)
            out[i + 2] = round((1 / length + 1) * 127.5)
            i += 3
    return Image.frombytes("RGB", (w, h), bytes(out))


def material(picture: Path, size: int, join: bool, strength: float, roughness: float, metallic: float,
             out: Path) -> dict:
    """albedo.png, height.png, normal.png, roughness.png and material.tres."""
    albedo = _fit(Image.open(picture).convert("RGB"), size, False)
    if join:
        albedo = seamless(albedo)
    grey = albedo.convert("L")
    # Blurred around the wrap, so the blur does not make its own seam.
    wide = Image.new("L", (size * 3, size * 3))
    for x in range(3):
        for y in range(3):
            wide.paste(grey, (x * size, y * size))
    height = wide.filter(ImageFilter.GaussianBlur(max(1, size / 512))).crop((size, size, size * 2, size * 2))
    mean = sum(n * v for v, n in enumerate(grey.histogram())) / (size * size)
    # Darker than usual reads as rougher, a little.
    rough = grey.point([max(0, min(255, round(roughness * 255 + (mean - v) * 0.25))) for v in range(256)])
    out.mkdir(parents=True, exist_ok=True)
    maps = {"albedo": albedo, "height": height, "normal": _normal(height, strength), "roughness": rough}
    for name, image in maps.items():
        image.save(out / f"{name}.png")
    (out / "material.tres").write_text(
        '[gd_resource type="StandardMaterial3D" load_steps=4 format=3]\n\n'
        '[ext_resource type="Texture2D" path="albedo.png" id="1"]\n'
        '[ext_resource type="Texture2D" path="normal.png" id="2"]\n'
        '[ext_resource type="Texture2D" path="roughness.png" id="3"]\n\n'
        '[resource]\n'
        'albedo_texture = ExtResource("1")\n'
        f'metallic = {metallic}\n'
        'roughness = 1.0\nroughness_texture = ExtResource("3")\nroughness_texture_channel = 4\n'
        'normal_enabled = true\nnormal_texture = ExtResource("2")\n', "utf-8")
    return {"size": size, "joined": join,
            "maps": {name: {"size": list(image.size), "seam": seam(image)} for name, image in maps.items()}}
