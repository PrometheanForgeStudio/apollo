"""Fetch gltfpack (meshoptimizer, MIT): smaller copies of finished models for the web.

    python -m tools.core.gltfpack_setup --yes      (in packages/pipeline; about 2 MB)

The release builds are pinned by checksum; the pins are adapted from image-to-3dlab's
bootstrap_gltfpack.py (Apache-2.0, commit 019edc4). Theirs, unlike the npm package, can write
WebP textures. A gltfpack already on this machine is used instead, and never replaced.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import os
import platform
import sys
import urllib.request
import zipfile
from pathlib import Path

from tools.core import locate

VERSION = "v1.3"
RELEASES = f"https://github.com/zeux/meshoptimizer/releases/download/{VERSION}/"
# (system, machine): (zip, sha256). The macOS build is Apple Silicon only, the others x86_64 only.
BUILDS = {
    ("darwin", "arm64"): ("gltfpack-macos.zip", "1002fe6a437aa005eca541502c27b8d2b184f91f4ad0c6d282e3614a1e35e75a"),
    ("linux", "x86_64"): ("gltfpack-ubuntu.zip", "0666d9dc40d60fe5b9a45f3fc24f8e6ca87112974bd5de9ca57152aa13d06017"),
    ("windows", "amd64"): ("gltfpack-windows.zip", "f6e9c09d66af23da3da71b86f0652d2413e81c734e0aecd1cd3d0e6e6e8645c0"),
}


def build() -> tuple[str, str] | None:
    return BUILDS.get((platform.system().lower(), platform.machine().lower()))


def folder() -> Path:
    override = os.environ.get("APOLLO_GLTFPACK_DIR")
    return Path(override).expanduser() if override else Path.home() / "apollo" / "engines" / "gltfpack"


def ours() -> Path:
    return folder() / ("gltfpack.exe" if sys.platform == "win32" else "gltfpack")


def executable() -> str | None:
    if ours().is_file():
        return str(ours())
    return locate.find("gltfpack", env_var="APOLLO_GLTFPACK")


def download() -> None:
    found = build()
    if not found:
        raise RuntimeError("meshoptimizer publishes no gltfpack build for this machine: build it from "
                           "https://github.com/zeux/meshoptimizer and set APOLLO_GLTFPACK")
    name, sha256 = found
    print(f"downloading {RELEASES + name}", flush=True)
    with urllib.request.urlopen(RELEASES + name, timeout=60) as response:
        data = response.read()
    if hashlib.sha256(data).hexdigest() != sha256:
        raise RuntimeError("the download does not match its expected checksum: not kept")
    folder().mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        ours().write_bytes(archive.read(ours().name))
    ours().chmod(0o755)
    print(f"ready: {ours()}", flush=True)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--yes", action="store_true", help="download about 2 MB without asking")
    if not ap.parse_args().yes:
        print("This downloads about 2 MB. Run again with --yes to agree.")
        return 1
    download()
    return 0


if __name__ == "__main__":
    sys.exit(main())
