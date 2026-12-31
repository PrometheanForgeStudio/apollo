"""Download the models that take a design apart into layers (about 1.1 GB).

    python -m tools.core.layers_setup            # says what it needs, then asks
    python -m tools.core.layers_setup --yes      # agreed beforehand

LayerD's matting model (cyberagent/layerd-birefnet, Apache-2.0) runs in the AI environment; LaMa
(Carve/LaMa-ONNX, Apache-2.0), which paints what was behind a layer, runs in the vision
environment, so Vision is installed first. Revisions and the LaMa file are pinned.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import urllib.request
from pathlib import Path

from muse.models.vision import install as vision_setup
from hephaestus.components.python_env import ai_python
from muse.lib.ai_defaults import hf_hub_cache

REPO = "cyberagent/layerd-birefnet"
REVISION = "679f743cd001fb5d6360e59e8e1904678c5fa734"
PATTERNS = ["config.json", "*.py", "model.safetensors"]
LAMA = ("https://huggingface.co/Carve/LaMa-ONNX/resolve/c3c0c9e468934d62e79c329e35d82dd09ff8c444/lama_fp32.onnx",
        208_044_816, "1faef5301d78db7dda502fe59966957ec4b79dd64e16f03ed96913c7a4eb68d6")
DOWNLOAD_GB = 1.1


def snapshot() -> Path:
    return hf_hub_cache() / ("models--" + REPO.replace("/", "--")) / "snapshots" / REVISION


def lama() -> Path:
    home = Path(os.environ.get("APOLLO_LAYERS_DIR", Path.home() / "apollo" / "models" / "layers")).expanduser()
    return home / "lama_fp32.onnx"


def missing() -> list[str]:
    out = [] if ai_python() else ["the AI Python environment is not set up"]
    out += ["Vision is not installed"] if vision_setup.missing() else []
    if not ((snapshot() / "model.safetensors").is_file() and lama().is_file()):
        out.append("weights not downloaded")
    return out


def _fetch_lama() -> None:
    address, size, digest = LAMA
    target = lama()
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
        raise RuntimeError("the LaMa download is not the file that was pinned: not kept")
    partial.replace(target)


def install() -> None:
    python = ai_python()
    if not python:
        raise RuntimeError("set up the AI Python environment first")
    code = "import json, sys; from huggingface_hub import snapshot_download; " \
           "snapshot_download(sys.argv[1], revision=sys.argv[2], allow_patterns=json.loads(sys.argv[3]))"
    env = {k: v for k, v in os.environ.items() if k != "HF_HUB_OFFLINE"}
    subprocess.run([python, "-I", "-c", code, REPO, REVISION, json.dumps(PATTERNS)], env=env, check=True)
    _fetch_lama()
    print(f"ready: {snapshot()}", flush=True)


def remove() -> None:
    """The LaMa file is Apollo's own; the matting model stays in the shared Hugging Face cache."""
    lama().unlink(missing_ok=True)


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
