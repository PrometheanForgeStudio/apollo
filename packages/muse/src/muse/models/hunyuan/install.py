"""Fetch Hunyuan3D 2.0 for Apple Silicon: the MLX port's code, its two environments and the weights.

    python -m tools.core.hunyuan_setup --yes      (in packages/pipeline, after agreeing to the licence)

On Linux with an NVIDIA or AMD card it installs Tencent's own 2.1 code instead (hunyuan_linux_setup).
The port is ZimengXiong's (MIT), taken from image-to-3dlab at a pinned commit. The weights are
Tencent's, under a licence that excludes the EU, the UK and South Korea (see tools/core/optin.py).
"""

from __future__ import annotations

import argparse
import os
import platform
import subprocess
import sys
from pathlib import Path

from muse.models.hunyuan import install_linux as official
from hephaestus import locate, optin

SOURCE_REPO = "https://github.com/Bingeljell/image-to-3dlab"
SOURCE_COMMIT = "019edc47351e8d0a5734517f1c286213456cfc9c"
SHAPE_REPO = "tencent/Hunyuan3D-2"
SHAPE_REVISION = "9cd649ba6913f7a852e3286bad86bfa9a2d83dcf"
SHAPE_FOLDER = "hunyuan3d-dit-v2-0"
PAINT_REPO = "zimengxiong/hunyuan3d-mlx-paint-large"
PAINT_REVISION = "b56e8b86b4d1e62b0bb3bbef7e2070d6ec22620e"
SHAPE_FILES = (f"{SHAPE_FOLDER}/config.yaml", f"{SHAPE_FOLDER}/model.fp16.safetensors")
PAINT_FILES = ("unet/config.json", "unet/diffusion_pytorch_model.safetensors", "vae/config.json",
               "vae/diffusion_pytorch_model.safetensors", "dinov2/config.json", "dinov2/model.safetensors",
               "dinov2/preprocessor_config.json", "scheduler/scheduler_config.json",
               "realesrgan/rrdbnet_mlx.safetensors")
DOWNLOAD_GB = 14.0      # 4.6 shape + 8.7 paint, and the two Python environments


def linux() -> bool:
    return sys.platform.startswith("linux")


def download_gb() -> float:
    return official.DOWNLOAD_GB if linux() else DOWNLOAD_GB


def engine_dir() -> Path:
    if linux():
        return official.engine_dir()
    override = os.environ.get("APOLLO_HUNYUAN_DIR")
    return Path(override).expanduser() if override else Path.home() / "apollo" / "engines" / "hunyuan3d-mlx"


def code_dir(part: str) -> Path:
    return engine_dir() / "source" / "hunyuan_mlx" / part


def python(part: str) -> Path:
    return code_dir(part) / ".venv" / "bin" / "python"


def shape_weights() -> Path:
    return engine_dir() / "source" / "hunyuan_mlx" / "shape" / "weights" / "Hunyuan3D-2" / SHAPE_FOLDER


def paint_weights() -> Path:
    # Where the port's paint script looks, relative to its own folder.
    return code_dir("paint") / "weights" / "hunyuan3d-paintpbr-v2-1"


def missing() -> list[str]:
    if linux():
        return official.missing()
    out = [f"{part} environment" for part in ("shape", "paint") if not python(part).is_file()]
    if not all((shape_weights().parent / f).is_file() for f in SHAPE_FILES):
        out.append("shape weights")
    if not all((paint_weights() / f).is_file() for f in PAINT_FILES):
        out.append("paint weights")
    return out


def _run(*argv: str | os.PathLike, env: dict | None = None) -> None:
    print("$ " + " ".join(str(a) for a in argv), flush=True)
    subprocess.run([str(a) for a in argv], check=True, env=env)


def _fetch(repo: str, revision: str, files: tuple[str, ...], into: Path) -> None:
    code = ("from huggingface_hub import snapshot_download; "
            f"snapshot_download({repo!r}, revision={revision!r}, allow_patterns={list(files)!r}, "
            f"local_dir={str(into)!r})")
    env = os.environ.copy()
    env.pop("HF_HUB_OFFLINE", None)
    _run(python("shape"), "-u", "-c", code, env=env)


def setup() -> None:
    if not optin.accepted("hunyuan3d"):
        raise RuntimeError("Hunyuan3D is off: agree to its licence first "
                           "(python -m tools component accept hunyuan3d --country <code> --yes)")
    if linux():
        official.setup()
        return
    if sys.platform != "darwin" or platform.machine() != "arm64":
        raise RuntimeError("Hunyuan3D runs on Apple Silicon, and on Linux with an NVIDIA or AMD card")
    git, uv = locate.find("git"), locate.find("uv")
    if not git or not uv:
        raise RuntimeError("git and uv are needed: install them first")
    source = engine_dir() / "source"
    if not (source / ".git").is_dir():
        source.parent.mkdir(parents=True, exist_ok=True)
        _run(git, "clone", "--filter=blob:none", "--no-checkout", SOURCE_REPO, source)
        _run(git, "-C", source, "sparse-checkout", "set", "hunyuan_mlx")
    _run(git, "-C", source, "checkout", "--detach", SOURCE_COMMIT)
    env = os.environ.copy()
    env.pop("VIRTUAL_ENV", None)
    for part in ("shape", "paint"):
        _run(uv, "sync", "--frozen", "--no-dev", "--project", code_dir(part), env=env)
    print("Downloading the shape weights (4.6 GB)", flush=True)
    _fetch(SHAPE_REPO, SHAPE_REVISION, SHAPE_FILES, shape_weights().parent)
    print("Downloading the paint weights (8.7 GB)", flush=True)
    _fetch(PAINT_REPO, PAINT_REVISION, PAINT_FILES, paint_weights())
    left = missing()
    if left:
        raise RuntimeError("still missing: " + ", ".join(left))
    print(f"Hunyuan3D is ready in {engine_dir()}", flush=True)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--yes", action="store_true", help=f"download about {download_gb():g} GB without asking")
    args = ap.parse_args()
    if not args.yes:
        print(f"This downloads about {download_gb():g} GB. Run again with --yes to agree.")
        return 1
    try:
        setup()
    except (RuntimeError, subprocess.CalledProcessError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
