"""Lists of pictures: one file that holds them in order, so that any number goes down one wire."""

from __future__ import annotations

import io
import zipfile
from pathlib import Path

from tools.core.imageops.base import Image, Operation, open_rgba, within

MOST = 256
PARTS = 8


def _numbered(inputs: dict[str, Path]) -> list[Path]:
    return [inputs[k] for k in sorted(inputs, key=lambda k: int(k.rsplit("_", 1)[1]))]


def _entries(path: Path) -> list[bytes]:
    """The pictures of a list, in order. Read by name into memory: nothing is unpacked to disk."""
    with zipfile.ZipFile(path) as z:
        names = sorted(n for n in z.namelist() if n.endswith(".png"))
        if len(names) > MOST:
            raise ValueError(f"a list holds at most {MOST} pictures")
        return [z.read(n) for n in names]


def _write(pictures: list[bytes], out: Path) -> dict[str, Path]:
    if not 1 <= len(pictures) <= MOST:
        raise ValueError(f"a list holds 1 to {MOST} pictures")
    out.mkdir(parents=True, exist_ok=True)
    path = out / "list.zip"
    with zipfile.ZipFile(path, "w") as z:
        for n, data in enumerate(pictures, 1):
            # A fixed date, so that the same pictures give the same file.
            z.writestr(zipfile.ZipInfo(f"{n:04d}.png", (1980, 1, 1, 0, 0, 0)), data)
    return {"list": path}


def _png(path: Path) -> bytes:
    data = io.BytesIO()
    open_rgba(path).save(data, "PNG")
    return data.getvalue()


def make(inputs: dict[str, Path], params: dict, out: Path) -> dict[str, Path]:
    return _write([_png(path) for path in _numbered(inputs)], out)


def join(inputs: dict[str, Path], params: dict, out: Path) -> dict[str, Path]:
    return _write([data for path in _numbered(inputs) for data in _entries(path)], out)


def split(inputs: dict[str, Path], params: dict, out: Path) -> dict[str, Path]:
    found = _entries(inputs["list"])
    start = int(within(params["start"], 1, MOST, "start"))
    if start > len(found):
        raise ValueError(f"the list holds {len(found)}: there is no picture {start}")
    out.mkdir(parents=True, exist_ok=True)
    made = {}
    for n, data in enumerate(found[start - 1:start - 1 + PARTS], 1):
        made[f"image_{n}"] = out / f"image_{n}.png"
        with Image.open(io.BytesIO(data)) as picture:
            picture.save(made[f"image_{n}"], "PNG")
    return made


OPERATIONS = (
    Operation("list.make", "Make a list", {"image_1": "image.png"}, {"list": "image.list"}, make),
    Operation("list.join", "Join lists", {"list_1": "image.list"}, {"list": "image.list"}, join),
    Operation("list.split", "Break a list", {"list": "image.list"}, {f"image_{n}": "image.png" for n in range(1, PARTS + 1)}, split),
)
