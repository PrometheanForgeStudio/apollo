"""A list: one file that holds others in order, so that any number goes down one wire."""

from __future__ import annotations

import re
import zipfile
from pathlib import Path

MOST = 256


def items(path: Path) -> list[tuple[str, bytes]]:
    """What a list holds, in order, with each file's suffix. Read by name into memory: nothing is
    unpacked to disk."""
    with zipfile.ZipFile(path) as z:
        names = sorted(n for n in z.namelist() if re.fullmatch(r"\d{4}\.[a-z0-9]{1,8}", n))
        if len(names) > MOST:
            raise ValueError(f"a list holds at most {MOST} files")
        return [(Path(n).suffix, z.read(n)) for n in names]


def write(entries: list, out: Path) -> dict[str, Path]:
    """`entries`: (suffix, bytes), or bytes alone for a PNG."""
    if not 1 <= len(entries) <= MOST:
        raise ValueError(f"a list holds 1 to {MOST} files")
    out.mkdir(parents=True, exist_ok=True)
    path = out / "list.zip"
    with zipfile.ZipFile(path, "w") as z:
        for n, item in enumerate(entries, 1):
            suffix, data = item if isinstance(item, tuple) else (".png", item)
            # A fixed date, so that the same files give the same list.
            z.writestr(zipfile.ZipInfo(f"{n:04d}{suffix}", (1980, 1, 1, 0, 0, 0)), data)
    return {"list": path}
