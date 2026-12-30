"""Install the PDF reader (pypdfium2) in a Python environment of its own.

    python -m tools.core.pdf_setup --yes      (in packages/pipeline; about 30 MB on disk)

pypdfium2 is BSD-3-Clause or Apache-2.0, and carries PDFium with the licences of what that bundles.
It runs as a separate program, so that a document that breaks PDFium takes nothing else with it.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

from tools.core import locate

VERSION = "5.16.1"
PILLOW = "12.3.0"
SIZE_GB = 0.03


def folder() -> Path:
    override = os.environ.get("APOLLO_PDF_DIR")
    return Path(override).expanduser() if override else Path.home() / "apollo" / "engines" / "pdf"


def python() -> Path:
    return folder() / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def marker() -> Path:
    """Written once the packages are in, so a half-made environment does not count."""
    return folder() / f"pypdfium2-{VERSION}"


def installed() -> bool:
    return marker().is_file() and python().is_file()


def install() -> None:
    uv = locate.find("uv", env_var="APOLLO_UV")
    if not uv:
        raise RuntimeError("install uv first")
    env = {k: v for k, v in os.environ.items() if k != "VIRTUAL_ENV"}
    if not python().is_file():
        subprocess.run([uv, "venv", "--python", "3.12", str(folder())], env=env, check=True)
    subprocess.run([uv, "pip", "install", "--python", str(python()), f"pypdfium2=={VERSION}",
                    f"pillow=={PILLOW}"], env=env, check=True)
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
        print("This downloads pypdfium2 and Pillow (about 30 MB on disk). Run again with --yes to agree.")
        return 1
    install()
    return 0


if __name__ == "__main__":
    sys.exit(main())
