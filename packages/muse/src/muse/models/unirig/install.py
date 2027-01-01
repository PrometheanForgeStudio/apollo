"""Set up UniRig (VAST-AI-Research): its code, its own Python 3.11 environment and its two checkpoints.

    python -m tools.core.unirig_setup --yes      (in packages/pipeline)

Linux on x86-64 with an NVIDIA card (Ampere to Ada or Hopper). Needs git, uv, a CUDA 12 toolkit
(nvcc) and a C++ compiler, because flash_attn is built from source, and the system's libEGL for
UniRig's renderer. Apollo has not run it: no NVIDIA card here.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import subprocess
import sys
from pathlib import Path

from hephaestus import gpu, locate

UPSTREAM = "https://github.com/VAST-AI-Research/UniRig.git"
COMMIT = "6793c6640ff01c8fb389f3993434124bb43d2933"
PYTHON_VERSION = "3.11"
TORCH, TORCHVISION, CUDA_TAG = "2.3.1", "0.18.1", "cu121"
PYG_WHEELS = f"https://data.pyg.org/whl/torch-{TORCH}+{CUDA_TAG}.html"
EXTENSIONS = ("spconv-cu121==2.3.8", "torch_scatter==2.1.2+pt23cu121", "torch_cluster==1.6.3+pt23cu121")
FLASH_ATTN = "flash-attn==2.5.9.post1"          # source only on PyPI: compiled here, which takes long
BUILD_PINS = ("setuptools<81", "wheel", "ninja", "packaging", "psutil")
WEIGHTS_REPO, WEIGHTS_REVISION = "VAST-AI/UniRig", "36842e2b5947e9e60f89275b83208c8e74071c63"
# file in the repository -> (bytes, SHA-256). UniRig looks for them under `experiments/`.
CHECKPOINTS = {
    "skeleton/articulation-xl_quantization_256/model.ckpt":
        (1_439_617_174, "d8cf9b42d56e7bc316d293597ecf8c4c39a8631cdd44a261ecf388242fabd0f4"),
    "skin/articulation-xl/model.ckpt":
        (4_375_464_854, "9d40cf42fb9d4c10d8b373d9f4f557c6fbbc5ebacae7ae6b3dce5a0d8a18bc33"),
}
# The skeleton model is shaped by this configuration; none of OPT's weights are fetched.
CONFIG_REPO, CONFIG_REVISION = "facebook/opt-350m", "08ab08cc4b72ff5593870b5d527cf4230323703c"
DOWNLOAD_GB = 11        # an estimate: 5.8 GB of checkpoints, the rest PyTorch, CUDA and packages
REQUIREMENTS = Path(__file__).resolve().parent / "requirements.txt"


def engine_dir() -> Path:
    override = os.environ.get("APOLLO_UNIRIG_DIR")
    return Path(override).expanduser() if override else Path.home() / "apollo" / "engines" / "unirig"


def code_dir() -> Path:
    return engine_dir() / "source"


def python() -> Path:
    return engine_dir() / ".venv" / "bin" / "python"


def hf_home() -> Path:
    return engine_dir() / "hf"


def checkpoint(name: str) -> Path:
    return code_dir() / "experiments" / name


def marker() -> Path:
    return engine_dir() / ".ready"          # written last, so a half install never looks installed


def supported() -> bool:
    return sys.platform == "linux" and gpu.linux_vendor() == "nvidia"


def missing() -> list[str]:
    if sys.platform != "linux":
        return ["it runs on Linux with an NVIDIA card only for now"]
    ready = marker().is_file() and marker().read_text(encoding="utf-8").strip() == COMMIT
    out = [] if ready and python().is_file() else ["code and Python environment are not set up"]
    if not all(checkpoint(n).is_file() and checkpoint(n).stat().st_size == size
               for n, (size, _) in CHECKPOINTS.items()):
        out.append("checkpoints not downloaded")
    return out


def environment() -> dict[str, str]:
    """For running UniRig: what setup put in the engine folder, and no downloads."""
    env = {k: v for k, v in os.environ.items() if k not in ("VIRTUAL_ENV", "PYTHONPATH", "HF_HUB_CACHE")}
    env.update(HF_HOME=str(hf_home()), HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
               WANDB_MODE="disabled", PYTHONUNBUFFERED="1")
    return env


def check_machine() -> str:
    """The nvcc to build with, or RuntimeError saying what this machine lacks."""
    if not supported():
        raise RuntimeError("UniRig needs Linux on x86-64 with an NVIDIA card")
    driver = gpu.driver_cuda()
    if driver is None or driver < (12, 1):
        raise RuntimeError("the NVIDIA driver must support CUDA 12.1 or newer")
    card = gpu.compute_capability()
    if card is None or not 80 <= int(card) < 120:
        raise RuntimeError("UniRig needs an NVIDIA card from the Ampere, Ada or Hopper generations "
                           "(flash_attn needs Ampere or newer; this PyTorch has no RTX 50 kernels)")
    nvcc = gpu.find("nvcc", "/usr/local/cuda/bin/nvcc")
    version = gpu.nvcc_version()
    if not nvcc or version is None or version[0] != 12:
        raise RuntimeError("install the CUDA 12 toolkit (nvcc): flash_attn is compiled on this machine")
    return nvcc


def _run(*argv: str | os.PathLike, env: dict | None = None) -> None:
    print("$ " + " ".join(str(a) for a in argv), flush=True)
    subprocess.run([str(a) for a in argv], check=True, env=env)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 22), b""):
            digest.update(block)
    return digest.hexdigest()


def _fetch(env: dict, repo: str, revision: str, name: str, **where: str) -> None:
    extra = "".join(f", {k}={v!r}" for k, v in where.items())
    code = f"from huggingface_hub import hf_hub_download; hf_hub_download({repo!r}, {name!r}, revision={revision!r}{extra})"
    _run(python(), "-u", "-c", code, env=env)


def setup() -> None:
    nvcc = check_machine()
    git, uv = locate.find("git", env_var="APOLLO_GIT"), locate.find("uv", env_var="APOLLO_UV")
    if not git or not uv:
        raise RuntimeError("git and uv are needed: install them first")
    marker().unlink(missing_ok=True)
    source = code_dir()
    if not (source / ".git").is_dir():
        source.mkdir(parents=True, exist_ok=True)
        _run(git, "init", "-q", source)
    _run(git, "-C", source, "fetch", "-q", "--depth", "1", UPSTREAM, COMMIT)
    _run(git, "-C", source, "checkout", "--force", "-q", COMMIT)
    env = {k: v for k, v in os.environ.items() if k not in ("VIRTUAL_ENV", "HF_HUB_OFFLINE", "HF_HUB_CACHE")}
    env.update(HF_HOME=str(hf_home()), CUDA_HOME=str(Path(nvcc).resolve().parent.parent))
    if not python().is_file():
        _run(uv, "venv", "--seed", "--python", PYTHON_VERSION, engine_dir() / ".venv", env=env)
    pip = [uv, "pip", "install", "--python", python()]
    torch = [f"torch=={TORCH}", f"torchvision=={TORCHVISION}"]
    _run(*pip, *torch, "--index-url", gpu.TORCH_INDEX + CUDA_TAG, env=env)
    _run(*pip, *EXTENSIONS, f"torch=={TORCH}", "--find-links", PYG_WHEELS, env=env)
    _run(*pip, "-r", REQUIREMENTS, f"torch=={TORCH}", env=env)
    _run(*pip, *BUILD_PINS, env=env)
    _run(*pip, "--no-build-isolation", FLASH_ATTN, f"torch=={TORCH}", env=env)
    for name, (size, sha) in CHECKPOINTS.items():
        path = checkpoint(name)
        if not path.is_file() or path.stat().st_size != size:
            print(f"Downloading {name} ({size / 1e9:.2f} GB)", flush=True)
            _fetch(env, WEIGHTS_REPO, WEIGHTS_REVISION, name, local_dir=str(source / "experiments"))
        if _sha256(path) != sha:
            raise RuntimeError(f"{path}: SHA-256 differs from the pinned one; delete it and set up again")
    _fetch(env, CONFIG_REPO, CONFIG_REVISION, "config.json")
    # A run asks for the branch, offline: point it at the revision just fetched.
    ref = hf_home() / "hub" / ("models--" + CONFIG_REPO.replace("/", "--")) / "refs" / "main"
    ref.parent.mkdir(parents=True, exist_ok=True)
    ref.write_text(CONFIG_REVISION, encoding="utf-8")
    marker().write_text(COMMIT + "\n", encoding="utf-8")
    left = missing()
    if left:
        raise RuntimeError("still missing: " + ", ".join(left))
    print(f"UniRig is installed in {engine_dir()}", flush=True)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--yes", action="store_true", help=f"download about {DOWNLOAD_GB} GB without asking")
    if not ap.parse_args().yes:
        print(f"This downloads about {DOWNLOAD_GB} GB. Run again with --yes to agree.")
        return 1
    try:
        setup()
    except (RuntimeError, OSError, subprocess.CalledProcessError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
