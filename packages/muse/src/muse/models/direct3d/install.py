"""Direct3D-V3 on Linux with an NVIDIA card: a coarse mesh and a picture in, a finer mesh out.

    python -m tools.core.direct3d_setup --yes              (geometry)
    python -m tools.core.direct3d_setup --yes --texture    (also its albedo painter, after approval)
    python -m tools.core.direct3d_setup --yes --vecshape   (also its coarse-mesh model, after approval)
    python -m tools.core.direct3d_setup --yes --qwen       (also its normal-map editor, after approval)

Apollo has not run it: no NVIDIA card here. The commands follow upstream's README at the pinned
commit. The three extras have restricted licences (`tools/core/optin.py`), so each is installed only
once the person has approved its own warning. Without VecShape, Apollo's own mesh is the coarse mesh.

The image encoder (DINOv3) is gated: request access on Hugging Face and run `hf auth login` first.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from hephaestus import gpu, locate, optin

UPSTREAM = "https://github.com/DreamTechAI/Direct3D-V3.git"
COMMIT = "9e5dbb7604f8e641735939c6b53a68f8d451c610"
WEIGHTS_REPO, WEIGHTS_REVISION = "wushuang98/Direct3D-V3-1.1", "f0054d67677fdc33b627d7420092ea44764421fa"
ENCODER_REPO = "facebook/dinov3-vith16plus-pretrain-lvd1689m"
ENCODER_REVISION = "c807c9eeea853df70aec4069e6f56b28ddc82acc"
FLASH_ATTN = "git+https://github.com/Dao-AILab/flash-attention.git@edb5c76ee329b18ed95d1f7ea9aa522a1331ab7d"
NVDIFFRAST = "git+https://github.com/NVlabs/nvdiffrast.git@253ac4fcea7de5f396371124af597e6cc957bfae"
VECSHAPE = "git+https://github.com/DreamTechAI/VecShape.git@d92b1cb522ff1b5979ffd671cdbc343807f21bc4"
VECSHAPE_REPO, VECSHAPE_REVISION = "wushuang98/VecShape", "91ce3b055dd3564e5db9f519e5a63195ce640050"
DINOV2_REPO, DINOV2_REVISION = "facebook/dinov2-large", "47b73eefe95e8d44ec3623f8890bd894b6ea2d6c"
QWEN_REPO, QWEN_REVISION = "Qwen/Qwen-Image-2.1-Turbo", "fc13ba1986fcb905854dc8de2f52eee395f49b5b"
PYTHON_VERSION = "3.12"
TORCH, VISION, TAG = "2.14.1", "0.29.1", "cu130"
CUDA = 13
GEOMETRY_PATTERNS = ["config.json", "model_index.json", "LICENSE", "shape_transformers_*/*"]
TEXTURE_PATTERNS = ["texture_transformers_1024/*"]
ENCODER_PATTERNS = ["config.json", "preprocessor_config.json", "model.safetensors", "LICENSE.md"]
DOWNLOAD_GB = 21.6          # weights and encoder; the Python environment comes on top
TEXTURE_DOWNLOAD_GB = 6.3
EXTRAS = {"texture": TEXTURE_DOWNLOAD_GB, "vecshape": 18.7, "qwen": 32.5}      # name -> GB of weights


def engine_dir() -> Path:
    override = os.environ.get("APOLLO_DIRECT3D_DIR")
    return Path(override).expanduser() if override else Path.home() / "apollo" / "engines" / "direct3d-v3"


def checkout() -> Path:
    return engine_dir() / "source"


def python() -> Path:
    return engine_dir() / ".venv" / "bin" / "python"


def weights() -> Path:
    return engine_dir() / "models" / "direct3d"


def encoder() -> Path:
    return engine_dir() / "models" / "dinov3"


def marker() -> Path:
    return engine_dir() / ".ready"          # written last, so a half build never looks installed


def approval(extra: str) -> str:
    """The licence warning an extra needs, as `optin` knows it."""
    return f"direct3d-{extra}"


def extra_marker(extra: str) -> Path:
    return engine_dir() / f".ready-{extra}"


def extra_folders(extra: str) -> list[Path]:
    """The weights only this extra uses."""
    models = engine_dir() / "models"
    return {"texture": [weights() / "texture_transformers_1024"],
            "vecshape": [models / "vecshape", models / "dinov2"],
            "qwen": [models / "qwen"]}[extra]


def missing() -> list[str]:
    return [] if marker().is_file() and python().is_file() else ["code, Python environment and weights"]


def environment() -> dict[str, str]:
    """For running the model: nothing is downloaded during a run."""
    env = {k: v for k, v in os.environ.items() if k not in ("VIRTUAL_ENV", "PYTHONPATH")}
    env.update(HF_HUB_OFFLINE="1", PYTHONUNBUFFERED="1", PYTORCH_CUDA_ALLOC_CONF="expandable_segments:True")
    return env


def supported() -> bool:
    return gpu.linux_vendor() == "nvidia"


def check_machine() -> None:
    """RuntimeError saying what the machine lacks."""
    if not supported():
        raise RuntimeError("Direct3D-V3 needs Linux on x86-64 with an NVIDIA card")
    capability = gpu.compute_capability()
    if capability and int(capability) < 80:          # FlashAttention 2 starts at Ampere
        raise RuntimeError("Direct3D-V3 needs an RTX 30 series card (compute capability 8.0) or newer")
    driver, nvcc = gpu.driver_cuda(), gpu.nvcc_version()
    if driver is None or driver < (CUDA, 0):
        raise RuntimeError(f"the NVIDIA driver must support CUDA {CUDA}.0 or newer")
    if nvcc is None or nvcc[0] != CUDA:
        raise RuntimeError(f"install the CUDA toolkit {CUDA}.x (nvcc) and a C++20 compiler: "
                           "the GPU extensions are compiled for your card")


def pip_commands(uv: str) -> list[list[str]]:
    pip = [uv, "pip", "install", "--python", str(python())]
    third = checkout() / "third_party"
    return [
        [*pip, f"torch=={TORCH}", f"torchvision=={VISION}", "--index-url", gpu.TORCH_INDEX + TAG],
        [*pip, "-r", str(checkout() / "requirements.txt"), "setuptools", "wheel", "packaging", "psutil", "ninja"],
        [*pip, "--no-build-isolation", FLASH_ATTN],
        [*pip, "--no-build-isolation", str(third / "voxelization"), str(third / "fill_holes")],
    ]


def texture_commands(uv: str) -> list[list[str]]:
    pip = [uv, "pip", "install", "--python", str(python())]
    return [
        [*pip, "xatlas", "opencv-python-headless"],
        [*pip, "--no-build-isolation", str(checkout() / "third_party" / "texture_voxelization"), NVDIFFRAST],
    ]


def vecshape_commands(uv: str) -> list[list[str]]:
    return [[uv, "pip", "install", "--python", str(python()), "--no-build-isolation", VECSHAPE]]


def _add(extra: str, uv: str, env: dict) -> None:
    print(f"Adding {extra} ({EXTRAS[extra]:g} GB of weights)", flush=True)
    models = engine_dir() / "models"
    if extra == "texture":
        for command in texture_commands(uv):
            _run(*command, env=env)
        _fetch(WEIGHTS_REPO, WEIGHTS_REVISION, TEXTURE_PATTERNS, weights(), env)
    elif extra == "vecshape":
        for command in vecshape_commands(uv):
            _run(*command, env=env)
        _fetch(VECSHAPE_REPO, VECSHAPE_REVISION, ["config.json", "model_index.json", "LICENSE", "dit/*",
                                                  "vae_decoder/*"], models / "vecshape", env)
        _fetch(DINOV2_REPO, DINOV2_REVISION, ["config.json", "preprocessor_config.json", "model.safetensors"],
               models / "dinov2", env)
    else:      # the editor is in diffusers, which the base install already has
        _fetch(QWEN_REPO, QWEN_REVISION, ["model_index.json", "LICENSE", "processor/*", "scheduler/*",
                                          "text_encoder/*", "transformer/*", "vae/*"], models / "qwen", env)
    extra_marker(extra).write_text("ready\n", encoding="utf-8")


def _run(*argv, env: dict | None = None) -> None:
    print("$ " + " ".join(str(a) for a in argv), flush=True)
    subprocess.run([str(a) for a in argv], check=True, env=env)


def _python(code: str, env: dict) -> None:
    _run(python(), "-I", "-u", "-c", code, env=env)


def _fetch(repo: str, revision: str, patterns: list[str], into: Path, env: dict) -> None:
    _python("from huggingface_hub import snapshot_download; "
            f"snapshot_download({repo!r}, revision={revision!r}, allow_patterns={patterns!r}, "
            f"local_dir={str(into)!r})", env)


def setup(extras: tuple[str, ...] = ()) -> None:
    for extra in extras:
        if not optin.accepted(approval(extra)):
            raise RuntimeError(f"approve the {optin.OPT_INS[approval(extra)].name} licence warning first "
                               "(Models & tools)")
    check_machine()
    git, uv = locate.find("git"), locate.find("uv")
    if not git or not uv:
        raise RuntimeError("git and uv are needed: install them first")
    source = checkout()
    if not (source / ".git").is_dir():
        source.mkdir(parents=True, exist_ok=True)
        _run(git, "init", "-q", source)
        _run(git, "-C", source, "fetch", "-q", "--depth", "1", UPSTREAM, COMMIT)
    _run(git, "-C", source, "checkout", "--force", "-q", COMMIT)
    marker().unlink(missing_ok=True)
    env = {k: v for k, v in os.environ.items() if k not in ("VIRTUAL_ENV", "HF_HUB_OFFLINE", "PYTHONPATH")}
    env["CXXFLAGS"] = "-std=c++20"
    if not python().is_file():
        _run(uv, "venv", "--python", PYTHON_VERSION, engine_dir() / ".venv", env=env)
    # The gate is asked first: it is quick, and the build below is not.
    _run(uv, "pip", "install", "--python", python(), "huggingface-hub", env=env)
    try:
        _python(f"from huggingface_hub import hf_hub_download; "
                f"hf_hub_download({ENCODER_REPO!r}, 'config.json', revision={ENCODER_REVISION!r})", env)
    except subprocess.CalledProcessError:
        raise RuntimeError(f"no access to DINOv3: request it at https://huggingface.co/{ENCODER_REPO}, "
                           "then run `hf auth login`") from None
    for command in pip_commands(uv):
        _run(*command, env=env)
    print(f"Downloading the weights ({DOWNLOAD_GB:g} GB)", flush=True)
    _fetch(WEIGHTS_REPO, WEIGHTS_REVISION, GEOMETRY_PATTERNS, weights(), env)
    _fetch(ENCODER_REPO, ENCODER_REVISION, ENCODER_PATTERNS, encoder(), env)
    marker().write_text(json.dumps({"commit": COMMIT, "revision": WEIGHTS_REVISION}) + "\n", encoding="utf-8")
    for extra in extras:
        _add(extra, uv, env)
    print(f"Direct3D-V3 is ready in {engine_dir()}", flush=True)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--yes", action="store_true", help="download the weights without asking")
    for extra, size in EXTRAS.items():
        ap.add_argument(f"--{extra}", action="store_true", help=f"also {extra} ({size:g} GB), after its approval")
    args = ap.parse_args()
    extras = tuple(e for e in EXTRAS if getattr(args, e))
    size = DOWNLOAD_GB + sum(EXTRAS[e] for e in extras)
    if not args.yes:
        print(f"This downloads about {size:g} GB of weights, plus PyTorch and CUDA libraries. "
              "Run again with --yes to agree.")
        return 1
    try:
        setup(extras)
    except (RuntimeError, subprocess.CalledProcessError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
