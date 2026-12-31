"""Download the Wan 2.1 video model for Apollo (about 19 GB). It runs in the AI environment.

    python -m tools.core.video_setup            # says what it needs, then asks
    python -m tools.core.video_setup --yes      # agreed beforehand

Wan-AI/Wan2.1-VACE-1.3B-diffusers (Apache-2.0) draws short videos from words, from pictures and from
other videos. The revision is pinned.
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

REPO = "Wan-AI/Wan2.1-VACE-1.3B-diffusers"
REVISION = "ec4d2cb062b548996b179d493fdd05340de702a1"
DOWNLOAD_GB = 19
PATTERNS = ["model_index.json", "scheduler/*", "tokenizer/*", "text_encoder/*", "transformer/*", "vae/*"]
WEIGHTS = ("text_encoder/model-00003-of-00003.safetensors", "transformer/diffusion_pytorch_model-00002-of-00002.safetensors",
           "vae/diffusion_pytorch_model.safetensors")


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
