"""Install the USD that still carries Apple's ARKit checker, to check USDZ files for AR Quick Look.

    python -m tools.core.usd_check_setup --yes      (in packages/pipeline; about 220 MB on disk)

OpenUSD dropped the checker after 25.x, so Blender 5.3 has none. This puts a pinned usd-core
(Tomorrow Open Source Technology License) in its own Python environment.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

from hephaestus import locate

VERSION = "25.5.1"
SIZE_GB = 0.22
SCRIPT = Path(__file__).resolve().parents[2] / "blender_scripts" / "check_usdz.py"


def folder() -> Path:
    override = os.environ.get("APOLLO_USD_CHECK_DIR")
    return Path(override).expanduser() if override else Path.home() / "apollo" / "engines" / "usd-check"


def python() -> Path:
    return folder() / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def marker() -> Path:
    """Written once the package is in, so a half-made environment does not count."""
    return folder() / f"usd-core-{VERSION}"


def installed() -> bool:
    return marker().is_file() and python().is_file()


def check(usdz: Path, timeout_s: int = 600) -> str:
    """check_usdz.py's ARKIT lines, or "" when the checker is not installed or cannot run."""
    if not installed():
        return ""
    try:
        ran = subprocess.run([str(python()), str(SCRIPT), str(usdz)], capture_output=True, text=True,
                             timeout=timeout_s, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return ran.stdout if not ran.returncode else ""


def install() -> None:
    uv = locate.find("uv", env_var="APOLLO_UV")
    if not uv:
        raise RuntimeError("install uv first")
    env = {k: v for k, v in os.environ.items() if k != "VIRTUAL_ENV"}
    if not python().is_file():
        subprocess.run([uv, "venv", "--python", "3.12", str(folder())], env=env, check=True)
    subprocess.run([uv, "pip", "install", "--python", str(python()), f"usd-core=={VERSION}"], env=env, check=True)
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
        print("This downloads usd-core (about 220 MB on disk). Run again with --yes to agree.")
        return 1
    install()
    return 0


if __name__ == "__main__":
    sys.exit(main())
