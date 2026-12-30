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


SHEET_PARTS = 8
_SCAN = 384  # the longest side the pieces are looked for at: enough to tell them apart, quick in Python


def _boxes(solid: Image.Image) -> list[tuple[int, int, int, int]]:
    """The box of each separate patch of white, left edge to right edge exclusive."""
    width, height = solid.size
    cells = solid.load()
    seen, found = set(), []
    for y in range(height):
        for x in range(width):
            if (x, y) in seen or not cells[x, y]:
                continue
            todo, box = [(x, y)], [x, y, x + 1, y + 1]
            seen.add((x, y))
            while todo:
                cx, cy = todo.pop()
                box = [min(box[0], cx), min(box[1], cy), max(box[2], cx + 1), max(box[3], cy + 1)]
                for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
                    if 0 <= nx < width and 0 <= ny < height and (nx, ny) not in seen and cells[nx, ny]:
                        seen.add((nx, ny))
                        todo.append((nx, ny))
            found.append(tuple(box))
    return found


def split_sheet(inputs: dict[str, Path], params: dict, out: Path) -> dict[str, Path]:
    """Each separate drawing of a sheet as a picture of its own, in reading order. What is apart
    from the background (transparency, else the colour of the top left corner) is a drawing."""
    im = open_rgba(inputs["image"])
    scale = min(1.0, _SCAN / max(im.size))
    small = im.resize((max(1, round(im.width * scale)), max(1, round(im.height * scale))), Image.BOX)
    alpha = small.getchannel("A")
    tolerance = within(params["tolerance"], 0, 255, "tolerance")
    if alpha.getextrema()[0] < 128:
        solid = alpha.point(lambda a: 255 if a >= 128 else 0)
    else:
        ground = Image.new("RGB", small.size, small.getpixel((0, 0))[:3])
        away = ImageChops.difference(small.convert("RGB"), ground)
        solid = away.convert("L").point(lambda v: 255 if v > tolerance else 0)
    for _ in range(within(params["join"], 0, 32, "join")):  # parts this close belong together
        solid = solid.filter(ImageFilter.MaxFilter(3))
    least = small.width * small.height * within(params["smallest"], 0.0, 1.0, "smallest")
    boxes = [b for b in _boxes(solid) if (b[2] - b[0]) * (b[3] - b[1]) >= least]
    if not boxes:
        raise ValueError("no separate drawing was found on the sheet; raise the tolerance or lower smallest")
    boxes = sorted(boxes, key=lambda b: (b[2] - b[0]) * (b[3] - b[1]), reverse=True)[:SHEET_PARTS]
    rows: list[list] = []
    for box in sorted(boxes, key=lambda b: b[1]):  # a drawing whose middle is inside a row is in it
        middle = (box[1] + box[3]) / 2
        row = next((r for r in rows if r[0][1] <= middle <= r[0][3]), None)
        row.append(box) if row else rows.append([box])
    ordered = [box for row in rows for box in sorted(row)]
    made = {}
    for number, (left, top, right, bottom) in enumerate(ordered, 1):
        whole = (int(left / scale), int(top / scale), min(im.width, round(right / scale)),
                 min(im.height, round(bottom / scale)))
        made[f"part_{number}"] = save(im.crop(whole), out, f"part_{number}")
    return made


def keep_subject(inputs: dict[str, Path], params: dict, out: Path) -> dict[str, Path]:
    """The picture at a new size and shape without cutting into or stretching what it shows: what is
    apart from the background is kept whole, with the background around it."""
    im = open_rgba(inputs["image"])
    width = within(params["width"], 1, 8192, "width")
    height = within(params["height"], 1, 8192, "height")
    margin = within(params["margin"], 0.0, 0.45, "margin")
    corner = im.getpixel((0, 0))
    if im.getchannel("A").getextrema()[0] < 128:
        ground, solid = (0, 0, 0, 0), im.getchannel("A").point(lambda a: 255 if a >= 128 else 0)
    else:
        away = ImageChops.difference(im.convert("RGB"), Image.new("RGB", im.size, corner[:3]))
        ground, solid = corner, away.convert("L").point(lambda v: 255 if v > 24 else 0)
    subject = im.crop(solid.getbbox() or (0, 0, *im.size))
    scale = min(width * (1 - 2 * margin) / subject.width, height * (1 - 2 * margin) / subject.height)
    subject = subject.resize((max(1, round(subject.width * scale)), max(1, round(subject.height * scale))),
                             Image.LANCZOS)
    made = Image.new("RGBA", (width, height), ground)
    made.paste(subject, ((width - subject.width) // 2, (height - subject.height) // 2))
    return {"image": save(made, out, "image")}


OPERATIONS = (
    Operation("image.keep-subject", "Resize around the subject", {"image": "image.png"}, {"image": "image.png"},
              keep_subject),
    Operation("image.split-sheet", "Split a sheet into its drawings", {"image": "image.png"},
              {f"part_{n}": "image.png" for n in range(1, SHEET_PARTS + 1)}, split_sheet),
    Operation("image.concat", "Join pictures", {"image_1": "image.png"}, {"image": "image.png"}, concat),
    Operation("image.crop", "Crop by numbers", {"image": "image.png"},
              {"image": "image.png", "region": "report.json"}, crop),
    Operation("image.paste", "Paste at a place", {"image": "image.png", "patch": "image.png"},
              {"image": "image.png"}, paste),
)
