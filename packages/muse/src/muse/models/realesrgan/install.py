"""Fetch the Real-ESRGAN x4plus weights the hero face uses (67 MB, BSD-3-Clause).

    python -m tools.core.realesrgan_setup --yes      (in packages/pipeline)
"""

from __future__ import annotations

import argparse
import hashlib
import os
import sys
import urllib.request
from pathlib import Path

URL = "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.1.0/RealESRGAN_x4plus.pth"
SHA256 = "4fa0d38905f75ac06eb49a7951b426670021be3018265fd191d2125df9d682f1"
SIZE = 67_040_989


def folder() -> Path:
    override = os.environ.get("APOLLO_REALESRGAN_DIR")
    return Path(override).expanduser() if override else Path.home() / "apollo" / "models" / "realesrgan"


def weights() -> Path:
    return folder() / "RealESRGAN_x4plus.pth"


def installed() -> bool:
    return weights().is_file() and weights().stat().st_size == SIZE


def download() -> None:
    folder().mkdir(parents=True, exist_ok=True)
    part = weights().with_suffix(".part")
    print(f"downloading {URL}", flush=True)
    with urllib.request.urlopen(URL, timeout=60) as response, open(part, "wb") as out:
        digest = hashlib.sha256()
        while block := response.read(1 << 20):
            digest.update(block)
            out.write(block)
    if digest.hexdigest() != SHA256:
        part.unlink()
        raise RuntimeError("the download does not match its expected checksum: not kept")
    part.replace(weights())
    print(f"ready: {weights()}", flush=True)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--yes", action="store_true", help="download 67 MB without asking")
    if not ap.parse_args().yes:
        print("This downloads 67 MB. Run again with --yes to agree.")
        return 1
    if not installed():
        download()
    return 0


if __name__ == "__main__":
    sys.exit(main())
