"""Set up the voice changer for Apollo (about 1.1 GB). Apple Silicon only.

    python -m tools.core.voice_setup            # says what it needs, then asks
    python -m tools.core.voice_setup --yes      # agreed beforehand

Seed-VC v2 in MLX (moonbox-dev/Seed-VC-v2-MLX, GPL-3.0), in a folder and a Python environment of
its own: Apollo runs its script as a separate program and holds none of its code. Every file is
pinned to a revision and a checksum.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import platform
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

from tools.core import locate

VERSION = "1"
DOWNLOAD_GB = 1.1
PACKAGES = ["mlx==0.32.5", "numpy==2.6.0", "soundfile==0.13.1", "soxr==1.1.0"]
SOURCE = ("https://huggingface.co/moonbox-dev/Seed-VC-v2-MLX/resolve/"
          "9e1544c2b92120a18c48ad81ed0f7d19d780bcde/fp16/")
FILES = {  # name -> (bytes, sha256)
    "config.json": (981, "f09e117de5912bb87741581471b8d291a8c135fcb28f509a120ed4033a222d43"),
    "mlx_model.py": (34115, "9c76f2c34084c0dc172f1cb648c85a46750ee63f623198a0b188ee38aa709363"),
    "content.safetensors": (518815689, "7604168241c452d3f04f6578c1639a412cb8c9e2db2cb1b16efd3034c9b36503"),
    "dit.safetensors": (135574600, "3c6b90404cca6e58fd763e6accd5b9af9f1835b4d40d10d62e37e1a9f66f4b1e"),
    "regulator.safetensors": (8402261, "0158c6d1473ee80c777175c847531f276e47788b8b93d45b8f31647c0ac00849"),
    "style.safetensors": (13749420, "6fab849738721c8c4c3765cdddb382111e268ec1334c66390cbddfa4f1af671a"),
    "vocoder.safetensors": (224440976, "4ec13b1a9b667698cf8f8821b57d246e07b07919110b2603e01c9277c9a2ff57"),
}


def folder() -> Path:
    return Path(os.environ.get("APOLLO_VOICE_DIR", Path.home() / "apollo" / "engines" / "voice-change")).expanduser()


def python() -> Path:
    return folder() / "bin" / "python"


def model() -> Path:
    return folder() / "model"


def marker() -> Path:
    """Written once everything is in, so a half-made set-up does not count."""
    return folder() / f"apollo-voice-{VERSION}"


def supported() -> bool:
    return sys.platform == "darwin" and platform.machine() == "arm64"


def missing() -> list[str]:
    return [] if marker().is_file() and python().is_file() else ["not set up"]


def _fetch(name: str) -> None:
    size, digest = FILES[name]
    target = model() / name
    if target.is_file() and target.stat().st_size == size:
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(name + ".partial")
    found = hashlib.sha256()
    with urllib.request.urlopen(SOURCE + name, timeout=60) as response, partial.open("wb") as out:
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
    subprocess.run([uv, "pip", "install", "--python", str(python()), *PACKAGES], env=env, check=True)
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
        print(f"This downloads about {DOWNLOAD_GB} GB (GPL-3.0). Run again with --yes to agree.")
        return 1
    install()
    return 0


if __name__ == "__main__":
    sys.exit(main())
