"""Fetch the Khronos glTF Validator (Apache-2.0): checks a model file against the glTF standard.

    python -m tools.core.gltf_validator_setup --yes      (in packages/pipeline; under 1 MB)

The JavaScript build from npm, run with Node: the same on every system and processor. The native
release builds are x86_64 only. The download is pinned by the registry's checksum, and npm and
its install scripts are not used.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import urllib.request
from pathlib import Path

from hephaestus import locate

VERSION = "2.0.0-dev.3.10"
URL = f"https://registry.npmjs.org/gltf-validator/-/gltf-validator-{VERSION}.tgz"
SHA512 = "odJ4k0tRkGXiDGn78yDBg+fBbAIvBnXxh3RwAta0emSxGtyagFE8B4xELB1oYe3S5RD8Ci3uZAsZaascH2LAEQ=="
FILES = ("index.js", "gltf_validator.dart.js", "package.json", "LICENSE", "NOTICES")
RUNNER = Path(__file__).resolve().parent / "validate.cjs"


def folder() -> Path:
    override = os.environ.get("APOLLO_GLTF_VALIDATOR_DIR")
    return Path(override).expanduser() if override else Path.home() / "apollo" / "engines" / "gltf-validator"


def installed() -> bool:
    return all((folder() / name).is_file() for name in FILES[:3])


def node() -> str | None:
    return locate.find("node", env_var="APOLLO_NODE")


def validate(model: Path, timeout_s: int = 600) -> dict:
    """The validator's report on a .glb or .gltf, as a short summary. ValueError when it cannot run."""
    if not node() or not installed():
        raise ValueError("the glTF Validator is not installed: add it from Models & tools (it needs Node.js)")
    try:
        ran = subprocess.run([node(), str(RUNNER), str(folder()), str(model)], capture_output=True, text=True,
                             timeout=timeout_s, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        raise ValueError("the glTF Validator took too long") from None
    if ran.returncode:
        raise ValueError(f"the glTF Validator failed: {ran.stderr.strip()[-300:]}")
    issues = json.loads(ran.stdout)["issues"]
    said = ("error", "warning", "info", "hint")
    return {"valid": not issues["numErrors"], "errors": issues["numErrors"], "warnings": issues["numWarnings"],
            "issues": [{"severity": said[m["severity"]], "code": m["code"], "message": m["message"],
                        "at": m.get("pointer", "")}
                       for m in sorted(issues["messages"], key=lambda m: m["severity"])[:30]]}


def download() -> None:
    print(f"downloading {URL}", flush=True)
    with urllib.request.urlopen(URL, timeout=60) as response:
        data = response.read()
    if base64.b64encode(hashlib.sha512(data).digest()).decode() != SHA512:
        raise RuntimeError("the download does not match its expected checksum: not kept")
    folder().mkdir(parents=True, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        for name in FILES:     # only the named files, each to a name of our choosing
            member = archive.extractfile(f"package/{name}")
            with member, (folder() / name).open("wb") as out:
                shutil.copyfileobj(member, out)
    print(f"ready: {folder()}", flush=True)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--yes", action="store_true", help="download under 1 MB without asking")
    if not ap.parse_args().yes:
        print("This downloads under 1 MB. Run again with --yes to agree.")
        return 1
    download()
    return 0


if __name__ == "__main__":
    sys.exit(main())
