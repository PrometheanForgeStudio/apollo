"""Sprite sheets: frames laid out in one, and a top-down sprite turned every way."""

from __future__ import annotations

import math
from pathlib import Path

from tools.core.imageops.base import Image, Operation, open_rgba, save, save_json, within


# Turned at this many times the size and sampled back, so that pixel edges stay whole.
FINE = 8


def _sheet(frames: list, names: list[str], columns: int, padding: int, out: Path) -> dict[str, Path]:
    width, height = max(f.width for f in frames), max(f.height for f in frames)
    columns = min(columns or math.ceil(math.sqrt(len(frames))), len(frames))
    rows = math.ceil(len(frames) / columns)
    size = (columns * width + (columns - 1) * padding, rows * height + (rows - 1) * padding)
    if max(size) > 8192:
        raise ValueError("the sheet would be larger than 8192 pixels a side")
    sheet = Image.new("RGBA", size, (0, 0, 0, 0))
    places = []
    for i, frame in enumerate(frames):
        x, y = i % columns * (width + padding), i // columns * (height + padding)
        sheet.paste(frame, (x + (width - frame.width) // 2, y + (height - frame.height) // 2))
        places.append({"name": names[i], "x": x, "y": y, "w": width, "h": height})
    layout = {"size": list(size), "cell": [width, height], "columns": columns, "frames": places}
    return {"sheet": save(sheet, out, "sheet"), "layout": save_json(layout, out, "layout")}


def sheet(inputs: dict[str, Path], params: dict, out: Path) -> dict[str, Path]:
    names = sorted(inputs, key=lambda k: int(k.rsplit("_", 1)[1]))
    return _sheet([open_rgba(inputs[n]) for n in names], names, within(params["columns"], 0, 256, "columns"),
                  within(params["padding"], 0, 256, "padding"), out)


def rotations(inputs: dict[str, Path], params: dict, out: Path) -> dict[str, Path]:
    """The sprite turned clockwise in equal steps. Right for a sprite seen from above, no other."""
    im = open_rgba(inputs["image"])
    directions = within(params["directions"], 2, 64, "directions")
    side = math.ceil(math.hypot(*im.size))
    if side > 512:
        raise ValueError("turn a sprite of at most 362 pixels a side")
    framed = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    framed.paste(im, ((side - im.width) // 2, (side - im.height) // 2))
    fine = framed.resize((side * FINE, side * FINE), Image.NEAREST)
    angles = [360 * i / directions for i in range(directions)]
    frames = [fine.rotate(-a, resample=Image.NEAREST).resize((side, side), Image.NEAREST) for a in angles]
    return _sheet(frames, [f"{round(a)}deg" for a in angles], min(directions, 8),
                  within(params["padding"], 0, 256, "padding"), out)


OPERATIONS = (
    Operation("sprite.sheet", "Lay frames out as a sheet",
              {"image_1": "image.png"}, {"sheet": "image.png", "layout": "report.json"}, sheet),
    Operation("sprite.rotations", "Turn a top-down sprite every way",
              {"image": "image.png"}, {"sheet": "image.png", "layout": "report.json"}, rotations),
)
