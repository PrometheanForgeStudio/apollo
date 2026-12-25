"""SAM 2.1 (Meta, Apache-2.0), used to see where a part is on a picture. Installed from Models and
dependencies; ai_scripts/place_parts.py runs it."""
from __future__ import annotations

from pathlib import Path

from tools.lib.ai_defaults import hf_hub_cache

REPO, REVISION = "facebook/sam2.1-hiera-large", "665f8e2ad61cf5f53d65644ff27c8ee525124610"
FILES = ["*.json", "model.safetensors"]


def weights() -> Path:
    return hf_hub_cache() / ("models--" + REPO.replace("/", "--")) / "snapshots" / REVISION / "model.safetensors"


__all__ = ["REPO", "REVISION", "FILES", "weights"]
