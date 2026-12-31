"""Write the Roblox-ready copy of one GLB into a new folder. Run with a Python that has numpy and Pillow."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from roblox_export import KINDS, export, write_folder


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("model", type=Path)
    ap.add_argument("out", type=Path, help="New folder to create")
    ap.add_argument("--kind", choices=KINDS)
    ap.add_argument("--height-studs", type=float)
    ap.add_argument("--longest-studs", type=float)
    args = ap.parse_args()
    try:
        result = export(args.model.read_bytes(), kind=args.kind, height_studs=args.height_studs,
                        longest_studs=args.longest_studs)
        write_folder(result, args.out)
    except ValueError as e:
        print(f"ROBLOX_ERROR {e}")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
