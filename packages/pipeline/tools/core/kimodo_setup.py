"""Set up text to motion for Apollo (about 2.6 GB). Apple Silicon only.

    python -m tools.core.kimodo_setup            # says what it needs, then asks
    python -m tools.core.kimodo_setup --yes      # agreed beforehand

kimodo-mlx in a Python environment of its own, with NVIDIA's Kimodo-SOMA-RP motion model and the
Qwen text encoder. The package pins every model file to a revision and a checksum, and checks them.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

from tools.core import locate

VERSION = "1"
PACKAGE = "kimodo-mlx==0.3.0"
DOWNLOAD_GB = 2.6


def folder() -> Path:
    return Path(os.environ.get("APOLLO_KIMODO_DIR", Path.home() / "apollo" / "engines" / "kimodo")).expanduser()


def python() -> Path:
    return folder() / "bin" / "python"


def models() -> Path:
    return folder() / "models"


def marker() -> Path:
    """Written once everything is in, so a half-made set-up does not count."""
    return folder() / f"apollo-kimodo-{VERSION}"


def missing() -> list[str]:
    return [] if marker().is_file() and python().is_file() else ["not set up"]


def install() -> None:
    uv = locate.find("uv", env_var="APOLLO_UV")
    if not uv:
        raise RuntimeError("install uv first")
    env = {k: v for k, v in os.environ.items() if k not in ("VIRTUAL_ENV", "HF_HUB_OFFLINE")}
    if not python().is_file():
        subprocess.run([uv, "venv", "--python", "3.12", str(folder())], env=env, check=True)
    subprocess.run([uv, "pip", "install", "--python", str(python()), PACKAGE], env=env, check=True)
    subprocess.run([str(python()), "-I", "-m", "kimodo_mlx", "download", "--text-encoder", "qwen",
                    "--models-dir", str(models())], env=env, check=True)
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
