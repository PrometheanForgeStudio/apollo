"""Download one pinned file: kept only when it is the file that was pinned."""

from __future__ import annotations

import hashlib
import urllib.request
from pathlib import Path


def pinned(address: str, size: int, digest: str | None, target: Path) -> None:
    if target.is_file() and target.stat().st_size == size:
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(target.name + ".partial")
    found = hashlib.sha256()
    with urllib.request.urlopen(address, timeout=60) as response, partial.open("wb") as out:
        while chunk := response.read(1 << 20):
            out.write(chunk)
            found.update(chunk)
    if partial.stat().st_size != size or (digest and found.hexdigest() != digest):
        partial.unlink()
        raise RuntimeError(f"{target.name} is not the file that was pinned: not kept")
    partial.replace(target)
    print(f"downloaded {target.name}", flush=True)
