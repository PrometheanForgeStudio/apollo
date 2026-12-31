"""Set up vision for Apollo: depth and surface normals, and body pose.

    python -m tools.core.vision_setup            # says what it needs, then asks
    python -m tools.core.vision_setup --yes      # agreed beforehand

Metric3D v2 (ViT small, ONNX) and MediaPipe's pose landmarker, in a Python environment of their
own. Both run on the processor. Versions and files are pinned.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

from hephaestus import locate

VERSION = "1"
DOWNLOAD_GB = 0.5
REQUIREMENTS = Path(__file__).resolve().parent / "ai_scripts" / "vision" / "requirements.txt"
FILES = {  # name -> (address, bytes, sha256)
    "metric3d-vit-small.onnx": ("https://huggingface.co/onnx-community/metric3d-vit-small/resolve/"
                                "ee63b95d92d2f629b3e019e88f57eea7c1e97d4b/onnx/model.onnx", 150739433, "674a665052f01bb2b64687200182f3380f0a462f4b6ef2e51fefd06c84d8ee75"),
    "pose_heavy.task": ("https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_heavy/"
                        "float16/1/pose_landmarker_heavy.task", 30664242, "64437af838a65d18e5ba7a0d39b465540069bc8aae8308de3e318aad31fcbc7b"),
}


def folder() -> Path:
    return Path(os.environ.get("APOLLO_VISION_DIR", Path.home() / "apollo" / "engines" / "vision")).expanduser()


def python() -> Path:
    return folder() / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def model_file(name: str) -> Path:
    return folder() / "models" / name


def marker() -> Path:
    """Written once everything is in, so a half-made set-up does not count."""
    return folder() / f"apollo-vision-{VERSION}"


def missing() -> list[str]:
    return [] if marker().is_file() and python().is_file() else ["not set up"]


def _fetch(name: str) -> None:
    address, size, digest = FILES[name]
    target = model_file(name)
    if target.is_file() and target.stat().st_size == size:
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_suffix(".partial")
    found = hashlib.sha256()
    with urllib.request.urlopen(address, timeout=60) as response, partial.open("wb") as out:
        while chunk := response.read(1 << 20):
            out.write(chunk)
            found.update(chunk)
    if found.hexdigest() != digest:
        partial.unlink()
        raise RuntimeError(f"{name} is not the file that was pinned: not kept")
    partial.replace(target)


def install() -> None:
    uv = locate.find("uv", env_var="APOLLO_UV")
    if not uv:
        raise RuntimeError("install uv first")
    env = {k: v for k, v in os.environ.items() if k != "VIRTUAL_ENV"}
    if not python().is_file():
        subprocess.run([uv, "venv", "--python", "3.12", str(folder())], env=env, check=True)
    subprocess.run([uv, "pip", "install", "--python", str(python()), "-r", str(REQUIREMENTS)], env=env, check=True)
    for name in FILES:
        _fetch(name)
    marker().write_text("installed\n", encoding="utf-8")
    print(f"ready: {folder()}", flush=True)


def remove() -> None:
    """Only a folder Apollo made: it holds the marker."""
    if not marker().is_file():
        raise RuntimeError(f"{folder()} is not a folder Apollo made: not removed")
    shutil.rmtree(folder())


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--yes", action="store_true", help="download without asking")
    if not ap.parse_args().yes:
        print(f"This downloads about {DOWNLOAD_GB} GB of models and packages. Run again with --yes to agree.")
        return 1
    install()
    return 0


if __name__ == "__main__":
    sys.exit(main())
