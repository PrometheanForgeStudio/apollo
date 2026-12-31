"""Comic pages and lighting spheres, drawn by Apollo."""

from __future__ import annotations

import math
import re
from pathlib import Path
from random import Random

from tools.core.imageops.base import Image, ImageDraw, Operation, colour, save, within


def _wrap(draw, text: str, font, width: int) -> str:
    lines = [""]
    for word in text.split():
        longer = f"{lines[-1]} {word}".strip()
        if lines[-1] and draw.textlength(longer, font=font) > width:
            lines.append(word)
        else:
            lines[-1] = longer
    return "\n".join(lines)


def page(inputs: dict[str, Path], params: dict, out: Path) -> dict[str, Path]:
    """The pictures of a list as panels of one page, each with its line of text in a box."""
    from PIL import ImageFont, ImageOps

    from tools.core.imageops.lists import _entries, _opened

    pictures = [_opened(data) for data in _entries(inputs["list"])]
    if not 1 <= len(pictures) <= 16:
        raise ValueError("a page holds 1 to 16 panels")
    width = int(within(params["width"], 256, 4096, "width"))
    height = int(within(params["height"], 256, 4096, "height"))
    gutter = int(within(params["gutter"], 0, 200, "gutter"))
    columns = int(within(params["columns"], 1, 4, "columns"))
    rows = math.ceil(len(pictures) / columns)
    w, h = (width - gutter * (columns + 1)) // columns, (height - gutter * (rows + 1)) // rows
    if w < 32 or h < 32:
        raise ValueError("the panels do not fit: use a larger page or a narrower gutter")
    made = Image.new("RGBA", (width, height), "white")
    draw = ImageDraw.Draw(made)
    font = ImageFont.load_default(size=max(12, width // 50))
    captions = str(params["captions"]).splitlines()
    fast = {int(v) for v in re.findall(r"\d+", str(params["speed_lines"]))}
    lettering = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    words = ImageDraw.Draw(lettering)
    for n, picture in enumerate(pictures):
        row, column = divmod(n, columns)
        if params["order"] == "right-to-left":
            column = columns - 1 - column
        # the last row may hold fewer: its panels stay at their places
        x, y = gutter + column * (w + gutter), gutter + row * (h + gutter)
        made.paste(ImageOps.fit(picture, (w, h)), (x, y))
        if n + 1 in fast:
            _speed_lines(draw, x, y, w, h, n)
        draw.rectangle((x, y, x + w - 1, y + h - 1), outline="black", width=3)
        said = captions[n] if n < len(captions) else ""
        _words(words, said, font, (x, y, w, h), params["order"] == "right-to-left")
    art = made.copy()
    made.alpha_composite(lettering)
    files = {"image": save(made, out, "page"), "art": save(art, out, "art"),
             "lettering": save(lettering, out, "lettering")}
    files["pdf"] = out / "page.pdf"
    made.convert("RGB").save(files["pdf"], "PDF", resolution=200.0)
    return files


def _words(draw, line: str, font, panel: tuple[int, int, int, int], mirrored: bool) -> None:
    """A panel's line: `|` parts several balloons or boxes, and `@top-left` and the like place one."""
    parts = [part.strip() for part in line.split("|") if part.strip()]
    used = {"top": 0, "bottom": 0}
    for n, part in enumerate(parts):
        place = re.match(r"@((?:top|bottom)(?:-(?:left|right))?|left|right)\s+", part)
        if place:
            where, part = place[1], part[place.end():]
        else:
            # several go down the panel from side to side, in the order they are read
            where = "" if len(parts) == 1 else ("left", "right")[(n + mirrored) % 2]
        edge = "bottom" if "bottom" in where else "top"
        side = -1 if "left" in where else 1 if "right" in where else 0
        used[edge] += _letter(draw, part, font, panel, side, edge == "bottom", used[edge])


def _letter(draw, said: str, font, panel: tuple[int, int, int, int], side: int, low: bool, taken: int) -> int:
    """A line in quotes is speech, in a balloon with a tail; anything else is a caption in a box.

    It goes to a `side` of the panel (-1, 0 or 1), at its top or bottom, past the `taken` height;
    returns the height it used.
    """
    x, y, w, h = panel
    speech = len(said) > 1 and said[0] in "\"“" and said[-1] in "\"”"
    said = said.strip("\"“”") if speech else said
    text = _wrap(draw, said, font, int(w * 0.5) if speech else w - 32)
    box = draw.multiline_textbbox((0, 0), text, font=font, align="center")
    wide, high = box[2] - box[0], box[3] - box[1]
    if not speech:
        left = {-1: x + 8, 0: x + (w - wide - 16) / 2, 1: x + w - wide - 24}[side if side or low else -1]
        top = y + h - 28 - high - taken if low else y + 8 + taken
        draw.rectangle((left, top, left + 16 + wide, top + 20 + high), fill="white", outline="black", width=2)
        draw.multiline_text((left + 8, top + 8), text, font=font, fill="black")
        return int(high + 28)
    across, down = wide / 2 * 1.42 + 8, high / 2 * 1.42 + 12  # an ellipse that holds the text's corners
    cx = {-1: x + across + 8, 0: x + w / 2, 1: x + w - across - 8}[side]
    cy = y + h - 12 - down - taken if low else y + 12 + down + taken
    up = -1 if low else 1  # the tail points into the panel
    tail = [(cx - 18, cy + up * down * 0.8), (cx + 12, cy + up * down * 0.85), (cx - 26, cy + up * (down + 36))]
    draw.polygon(tail, fill="white", outline="black", width=3)
    draw.ellipse((cx - across, cy - down, cx + across, cy + down), fill="white", outline="black", width=3)
    draw.polygon([tail[0], tail[1], (tail[2][0] + 6, tail[2][1] - up * 14)], fill="white")
    draw.multiline_text((cx - wide / 2 - box[0], cy - high / 2 - box[1]), text, font=font, fill="black",
                        align="center")
    return int(down * 2 + 44)


def _speed_lines(draw, x: int, y: int, w: int, h: int, seed: int) -> None:
    """Thin wedges from the panel's edge toward its middle, the same every time."""
    random = Random(seed)
    cx, cy = x + w / 2, y + h / 2
    for k in range(90):
        angle = (k + random.random()) * math.tau / 90
        far = min(w / 2 / max(abs(math.cos(angle)), 1e-6), h / 2 / max(abs(math.sin(angle)), 1e-6))
        near = far * random.uniform(0.8, 0.94)
        spread = random.uniform(0.003, 0.008)
        draw.polygon([(cx + math.cos(angle) * near, cy + math.sin(angle) * near),
                      (cx + math.cos(angle - spread) * far, cy + math.sin(angle - spread) * far),
                      (cx + math.cos(angle + spread) * far, cy + math.sin(angle + spread) * far)], fill="black")


def lighting_sphere(inputs: dict[str, Path], params: dict, out: Path) -> dict[str, Path]:
    """A grey ball lit from one side: a picture of a light, to give to a picture editor."""
    size = int(within(params["size"], 64, 1024, "size"))
    azimuth, elevation = math.radians(float(params["azimuth"])), math.radians(float(params["elevation"]))
    light = (math.sin(azimuth) * math.cos(elevation), math.sin(elevation),
             math.cos(azimuth) * math.cos(elevation))
    tint = [c / 255 for c in colour(params["colour"])]
    strength, ambient = float(params["intensity"]), float(params["ambient"])
    made = Image.new("RGBA", (size, size), (0, 0, 0, 255))
    pixels = made.load()
    for row in range(size):
        y = 1 - 2 * (row + 0.5) / size
        for column in range(size):
            x = 2 * (column + 0.5) / size - 1
            if (rest := 1 - (x * x + y * y) / 0.81) <= 0:
                continue
            normal = (x / 0.9, y / 0.9, math.sqrt(rest))
            lit = max(0.0, sum(a * b for a, b in zip(normal, light))) * strength
            pixels[column, row] = (*(min(255, int(200 * (ambient + lit * t))) for t in tint), 255)
    return {"image": save(made, out, "light")}


OPERATIONS = (
    Operation("image.page", "Lay out a page", {"list": "image.list"},
              {"image": "image.png", "art": "image.png", "lettering": "image.png", "pdf": "document.pdf"}, page),
    Operation("image.lighting-sphere", "Picture a light", {}, {"image": "image.png"}, lighting_sphere),
)
