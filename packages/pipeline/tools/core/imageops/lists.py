"""Lists of pictures: one file that holds them in order, so that any number goes down one wire."""

from __future__ import annotations

import io
import math
import re
import zipfile
from pathlib import Path

from tools.core.imageops.base import Image, ImageDraw, Operation, open_rgba, within

MOST = 256
PARTS = 8


PICTURES = (".png", ".jpg", ".jpeg", ".webp", ".tga", ".tiff")


def _numbered(inputs: dict[str, Path]) -> list[Path]:
    return [inputs[k] for k in sorted(inputs, key=lambda k: int(k.rsplit("_", 1)[1]))]


def _items(path: Path) -> list[tuple[str, bytes]]:
    """What a list holds, in order, with each file's suffix. Read by name into memory: nothing is
    unpacked to disk."""
    with zipfile.ZipFile(path) as z:
        names = sorted(n for n in z.namelist() if re.fullmatch(r"\d{4}\.[a-z0-9]{1,8}", n))
        if len(names) > MOST:
            raise ValueError(f"a list holds at most {MOST} files")
        return [(Path(n).suffix, z.read(n)) for n in names]


def _entries(path: Path) -> list[bytes]:
    """The pictures of a list, for what can only take pictures."""
    found = _items(path)
    if other := next((suffix for suffix, _ in found if suffix != ".png"), None):
        raise ValueError(f"this takes a list of pictures, and the list holds a {other} file")
    return [data for _, data in found]


def _write(items: list, out: Path) -> dict[str, Path]:
    """`items`: (suffix, bytes), or bytes alone for a PNG."""
    if not 1 <= len(items) <= MOST:
        raise ValueError(f"a list holds 1 to {MOST} files")
    out.mkdir(parents=True, exist_ok=True)
    path = out / "list.zip"
    with zipfile.ZipFile(path, "w") as z:
        for n, item in enumerate(items, 1):
            suffix, data = item if isinstance(item, tuple) else (".png", item)
            # A fixed date, so that the same files give the same list.
            z.writestr(zipfile.ZipInfo(f"{n:04d}{suffix}", (1980, 1, 1, 0, 0, 0)), data)
    return {"list": path}


def _item(path: Path) -> tuple[str, bytes]:
    """A file as a list keeps it: a picture becomes PNG, anything else stays as it is."""
    suffix = path.suffix.lower()
    if suffix not in PICTURES:
        return suffix, path.read_bytes()
    data = io.BytesIO()
    open_rgba(path).save(data, "PNG")
    return ".png", data.getvalue()


def make(inputs: dict[str, Path], params: dict, out: Path) -> dict[str, Path]:
    return _write([_item(path) for path in _numbered(inputs)], out)


def join(inputs: dict[str, Path], params: dict, out: Path) -> dict[str, Path]:
    return _write([item for path in _numbered(inputs) for item in _items(path)], out)


def split(inputs: dict[str, Path], params: dict, out: Path) -> dict[str, Path]:
    found = _items(inputs["list"])
    start = int(within(params["start"], 1, MOST, "start"))
    if start > len(found):
        raise ValueError(f"the list holds {len(found)}: there is no number {start}")
    out.mkdir(parents=True, exist_ok=True)
    made = {}
    for n, (suffix, data) in enumerate(found[start - 1:start - 1 + PARTS], 1):
        made[f"item_{n}"] = out / f"item_{n}{suffix}"
        made[f"item_{n}"].write_bytes(data)
    return made


def _opened(data: bytes):
    with Image.open(io.BytesIO(data)) as picture:
        return picture.convert("RGBA")


def numbered(inputs: dict[str, Path], params: dict, out: Path) -> dict[str, Path]:
    """Every picture of a list on one sheet with its number, so that one look can name some of them."""
    from PIL import ImageFont

    found = _entries(inputs["list"])
    columns = math.ceil(math.sqrt(len(found)))
    cell = min(384, 4096 // columns)
    sheet = Image.new("RGBA", (cell * columns, cell * math.ceil(len(found) / columns)), "white")
    draw, font = ImageDraw.Draw(sheet), ImageFont.load_default(size=cell // 10)
    for n, data in enumerate(found):
        x, y = n % columns * cell, n // columns * cell
        picture = _opened(data)
        picture.thumbnail((cell - 8, cell - 8))
        sheet.alpha_composite(picture, (x + (cell - picture.width) // 2, y + (cell - picture.height) // 2))
        draw.rectangle((x, y, x + cell // 6, y + cell // 8), fill="black")
        draw.text((x + 6, y + 2), str(n + 1), font=font, fill="white")
    out.mkdir(parents=True, exist_ok=True)
    path = out / "sheet.png"
    sheet.save(path)
    return {"image": path}


def pick(inputs: dict[str, Path], params: dict, out: Path) -> dict[str, Path]:
    """The pictures of a list whose numbers are named, in the order named."""
    found = _items(inputs["list"])
    numbers = [int(n) for n in re.findall(r"\d+", str(params["numbers"]))]
    if not numbers:
        raise ValueError("no picture was named")
    if wrong := [n for n in numbers if not 1 <= n <= len(found)]:
        raise ValueError(f"the list holds {len(found)}: there is no picture {wrong[0]}")
    return _write([found[n - 1] for n in dict.fromkeys(numbers)], out)


OPERATIONS = (
    Operation("list.numbered", "Number a list's pictures", {"list": "image.list"}, {"image": "image.png"}, numbered),
    Operation("list.pick", "Pick from a list", {"list": "image.list"}, {"list": "image.list"}, pick),
    Operation("list.make", "Make a list", {"item_1": "image.png"}, {"list": "image.list"}, make),
    Operation("list.join", "Join lists", {"list_1": "image.list"}, {"list": "image.list"}, join),
    Operation("list.split", "Break a list", {"list": "image.list"}, {f"item_{n}": "image.png" for n in range(1, PARTS + 1)}, split),
)
