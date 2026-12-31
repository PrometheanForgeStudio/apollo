"""Ready a picture for the pixel-art redraw: on white, its longest side 8 x the pixel canvas."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from PIL import Image

BLOCK = 8      # the redraw model paints one art pixel as BLOCK x BLOCK


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("picture", type=Path)
    ap.add_argument("--canvas", type=int, required=True, help="art pixels along the longest side")
    ap.add_argument("--out", type=Path, required=True, help="folder for input.png and size.json")
    args = ap.parse_args()
    source = Image.open(args.picture).convert("RGBA")
    flat = Image.new("RGBA", source.size, "white")
    flat.alpha_composite(source)
    scale = args.canvas * BLOCK / max(source.size)
    size = [max(2 * BLOCK, round(side * scale / (2 * BLOCK)) * 2 * BLOCK) for side in source.size]
    flat.convert("RGB").resize(size, Image.Resampling.LANCZOS).save(args.out / "input.png")
    (args.out / "size.json").write_text(json.dumps(size), encoding="utf-8")


if __name__ == "__main__":
    main()
