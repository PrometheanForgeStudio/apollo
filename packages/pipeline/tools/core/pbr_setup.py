"""Download Marigold's material model for Apollo (about 2.6 GB). It runs in the AI environment.

    python -m tools.core.pbr_setup            # says what it needs, then asks
    python -m tools.core.pbr_setup --yes      # agreed beforehand

prs-eth/marigold-iid-appearance-v1-1 (CreativeML OpenRAIL++-M) gives albedo, roughness and
metalness of a picture. The revision is pinned.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from tools.core.components.python_env import ai_python
from tools.lib.ai_defaults import hf_hub_cache

REPO = "prs-eth/marigold-iid-appearance-v1-1"
REVISION = "e7280a0a0fc5a0df0b36050882b3d8b77da22fd9"
DOWNLOAD_GB = 2.6
PATTERNS = ["model_index.json", "scheduler/*", "tokenizer/*", "text_encoder/config.json", "unet/config.json",
            "vae/config.json", "*.fp16.safetensors"]
WEIGHTS = ("text_encoder/model.fp16.safetensors", "unet/diffusion_pytorch_model.fp16.safetensors",
           "vae/diffusion_pytorch_model.fp16.safetensors")


def snapshot() -> Path:
    return hf_hub_cache() / ("models--" + REPO.replace("/", "--")) / "snapshots" / REVISION


def missing() -> list[str]:
    out = [] if ai_python() else ["the AI Python environment is not set up"]
    if not all((snapshot() / name).is_file() for name in WEIGHTS):
        out.append("weights not downloaded")
    return out


def install() -> None:
    python = ai_python()
    if not python:
        raise RuntimeError("set up the AI Python environment first")
    code = "import json, sys; from huggingface_hub import snapshot_download; " \
           "snapshot_download(sys.argv[1], revision=sys.argv[2], allow_patterns=json.loads(sys.argv[3]))"
    env = {k: v for k, v in os.environ.items() if k != "HF_HUB_OFFLINE"}
    subprocess.run([python, "-I", "-c", code, REPO, REVISION, json.dumps(PATTERNS)], env=env, check=True)
    print(f"ready: {snapshot()}", flush=True)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--yes", action="store_true", help="download without asking")
    if not ap.parse_args().yes:
        print(f"This downloads about {DOWNLOAD_GB} GB. Run again with --yes to agree.")
        return 1
    install()
    return 0


if __name__ == "__main__":
    sys.exit(main())
