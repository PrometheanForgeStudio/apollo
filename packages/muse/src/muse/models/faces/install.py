"""Download the models that find and restore faces (about 0.35 GB).

    python -m tools.core.faces_setup            # says what it needs, then asks
    python -m tools.core.faces_setup --yes      # agreed beforehand

MediaPipe's face landmarker (Apache-2.0) finds faces; GFPGAN 1.4 (ONNX conversion) restores them.
Both run in the vision environment, on the processor, so Vision is installed first. Files are pinned.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from hephaestus import fetch
from muse.models.vision import install as vision_setup

DOWNLOAD_GB = 0.35
FILES = {  # name -> (address, bytes, sha256)
    "face_landmarker.task": ("https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/"
                             "float16/1/face_landmarker.task", 3758596,
                             "64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff"),
    "gfpgan_1.4.onnx": ("https://huggingface.co/facefusion/models-3.0.0/resolve/"
                        "728b9659bd9691bf32cbf7f61af478d94b7ba81e/gfpgan_1.4.onnx", 340299087,
                        "accc4757b26bdb89b32b4d3500d4f79c9dff97c1dd7c7104bf9dcb95e3311385"),
}


def folder() -> Path:
    return Path(os.environ.get("APOLLO_FACES_DIR", Path.home() / "apollo" / "models" / "faces")).expanduser()


def missing() -> list[str]:
    out = ["Vision is not installed"] if vision_setup.missing() else []
    if not all((folder() / name).is_file() for name in FILES):
        out.append("weights not downloaded")
    return out


def install() -> None:
    for name, (address, size, digest) in FILES.items():
        fetch.pinned(address, size, digest, folder() / name)
    print(f"ready: {folder()}", flush=True)


def remove() -> None:
    for name in FILES:
        (folder() / name).unlink(missing_ok=True)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--yes", action="store_true", help="download without asking")
    if not ap.parse_args().yes:
        print(f"This downloads about {DOWNLOAD_GB} GB of models. Run again with --yes to agree.")
        return 1
    install()
    return 0


if __name__ == "__main__":
    sys.exit(main())
