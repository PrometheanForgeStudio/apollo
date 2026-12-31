"""Hunyuan3D 2.1 on Linux: Tencent's own code, built for an NVIDIA (CUDA) or AMD (ROCm) card.

    python -m tools.core.hunyuan_setup --yes      (the same command as on a Mac)

Adapted from image-to-3dlab's bootstrap_hunyuan_cuda.py, bootstrap_hunyuan_rocm.py and
patch_hunyuan_rocm.py (Apache-2.0, commit 019edc4). Apollo has not run it: no Linux GPU here.
Weights: 19.5 GB, kept with their own Hugging Face cache inside the engine folder. Shape needs
about 10 GB of GPU memory and paint about 21 GB, one after the other.
"""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

from hephaestus import gpu, locate
from muse.models.realesrgan import install as realesrgan_setup

UPSTREAM = "https://github.com/Tencent-Hunyuan/Hunyuan3D-2.1.git"
COMMIT = "82920d643c0dc2f7bfd7255f45f62d386edfe60c"
PYTHON_VERSION = "3.11"
HUNYUAN_REPO, HUNYUAN_REVISION = "tencent/Hunyuan3D-2.1", "0b94677654c57bb9a6b6845cd7b704ccf551d327"
DINO_REPO, DINO_REVISION = "facebook/dinov2-giant", "611a9d42f2335e0f921f1e313ad3c1b7178d206d"
SHAPE_PATTERNS = ["hunyuan3d-dit-v2-1/*", "hunyuan3d-vae-v2-1/*"]
PAINT_PATTERNS = ["hunyuan3d-paintpbr-v2-1/*"]
DINO_FILES = ["config.json", "preprocessor_config.json", "model.safetensors"]
DOWNLOAD_GB = 19.5
LOCK = Path(__file__).resolve().parent / "cuda.txt"
# The Gradio demo's web stack, training-only packages, and a CUDA wheel nothing imports.
SKIP = {"gradio", "fastapi", "uvicorn", "deepspeed", "pythreejs", "cupy-cuda12x"}
# upstream's onnxruntime 1.16.3 asks for an executable stack, which current kernels refuse
REPLACED = {"onnxruntime": "onnxruntime>=1.18"}
BUILD_PINS = ["setuptools<81", "wheel", "ninja", "pybind11"]      # 81+ dropped pkg_resources

# --- the AMD fixes to upstream's code: (file, anchor, replacement, proof, how many) -----------------
_SDPA = """\
        hidden_states = F.scaled_dot_product_attention(
            query, key, value, attn_mask=attention_mask, dropout_p=0.0, is_causal=False
        )"""
# Same maths in pieces along the query axis, so the paint stage fits a 20 GB card.
_SDPA_CHUNKED = """\
        # apollo: chunk the sequence axis
        chunk = int(os.environ.get("HY3D_SDPA_QUERY_CHUNK", "0") or 0)
        if chunk > 0 and query.shape[-2] > chunk:
            parts = []
            for i in range(0, query.shape[-2], chunk):
                mask = None if attention_mask is None else attention_mask[..., i:i + chunk, :]
                parts.append(F.scaled_dot_product_attention(
                    query[..., i:i + chunk, :], key, value, attn_mask=mask, dropout_p=0.0, is_causal=False))
            hidden_states = torch.cat(parts, dim=-2)
        else:
            hidden_states = F.scaled_dot_product_attention(
                query, key, value, attn_mask=attention_mask, dropout_p=0.0, is_causal=False
            )"""
_ATTN = "hy3dpaint/hunyuanpaintpbr/unet/attn_processor.py"
_DEVICE = '            processed_hs = rearrange(pbr_hs, "b n_pbrs n l c -> (b n_pbrs n) l c")'
ROCM_PATCHES = (
    # upstream looks a timestep up by exact float equality and crashes when none matches
    ("hy3dshape/hy3dshape/schedulers.py", "        indices = (schedule_timesteps == timestep).nonzero()",
     "        # apollo: nearest match, not float equality\n"
     "        indices = (schedule_timesteps - timestep).abs().argmin().reshape(1)", "nearest match", 2),
    (_ATTN, "import torch.nn.functional as F", "import torch.nn.functional as F\nimport os  # apollo: chunk size",
     "import os  # apollo", 1),
    (_ATTN, _SDPA, _SDPA_CHUNKED, "chunk the sequence axis", 1),
    # a hardcoded cuda:0 overrides CPU offload
    (_ATTN, _DEVICE + '.to("cuda:0")', "            # apollo: follow the tensor\n" + _DEVICE,
     "apollo: follow the tensor", 1),
)


def patch_checkout(root: Path) -> None:
    """Apply the AMD fixes once; an upstream that no longer matches stops the install."""
    for name, anchor, replacement, proof, count in ROCM_PATCHES:
        path = root / name
        text = path.read_text(encoding="utf-8")
        if proof in text:
            continue
        if text.count(anchor) != count:
            raise RuntimeError(f"{name} no longer matches the AMD fix; check the pinned commit")
        path.write_text(text.replace(anchor, replacement), encoding="utf-8")


def engine_dir() -> Path:
    override = os.environ.get("APOLLO_HUNYUAN_DIR")
    return Path(override).expanduser() if override else Path.home() / "apollo" / "engines" / "hunyuan3d-2.1"


def checkout() -> Path:
    return engine_dir() / "source"


def python() -> Path:
    return engine_dir() / ".venv" / "bin" / "python"


def marker() -> Path:
    return engine_dir() / ".ready"          # written last, so a half build never looks installed


def hf_home() -> Path:
    return engine_dir() / "hf"


def shape_models() -> Path:
    return engine_dir() / "models"          # upstream's HY3DGEN_MODELS


def missing() -> list[str]:
    return [] if marker().is_file() and python().is_file() else ["code, Python environment and weights"]


def environment() -> dict[str, str]:
    """For running the generator: the weights where the installer put them, and no downloads."""
    env = {k: v for k, v in os.environ.items() if k != "VIRTUAL_ENV"}
    env.update(HF_HOME=str(hf_home()), HY3DGEN_MODELS=str(shape_models()), HF_HUB_OFFLINE="1",
               PYTHONUNBUFFERED="1", PYTORCH_CUDA_ALLOC_CONF="expandable_segments:True")
    env.pop("HF_HUB_CACHE", None)
    return env


def route() -> dict:
    """What to install here, or RuntimeError saying what the machine lacks."""
    vendor = gpu.linux_vendor()
    if vendor == "nvidia":
        blackwell = gpu.compute_capability() == "120"      # RTX 50: too new for upstream's torch 2.5.1
        torch, vision, tag, minimum = (("2.7.1", "0.22.1", "cu128", (12, 8)) if blackwell else
                                       ("2.5.1", "0.20.1", "cu124", (12, 4)))
        driver, nvcc = gpu.driver_cuda(), gpu.nvcc_version()
        if driver is None or driver < minimum:
            raise RuntimeError(f"the NVIDIA driver must support CUDA {minimum[0]}.{minimum[1]} or newer")
        if nvcc is None or nvcc[0] != 12 or nvcc < minimum:
            raise RuntimeError(f"install the CUDA toolkit 12.x (nvcc), {minimum[0]}.{minimum[1]} or newer: "
                               "the paint stage's rasterizer is compiled for your card")
        return {"vendor": vendor, "torch": torch, "vision": vision, "tag": tag}
    if vendor == "amd":
        build = gpu.rocm_torch(gpu.rocm_version())
        if build is None:
            raise RuntimeError("install ROCm 6.2 to 7.2: PyTorch has no build for this machine's ROCm")
        if not gpu.hipcc() or not gpu.gfx_targets():
            raise RuntimeError("the HIP compiler (hipcc) and a card rocminfo reports are needed")
        return {"vendor": vendor, "tag": build[0], "torch": build[1], "vision": build[2]}
    raise RuntimeError("Hunyuan3D 2.1 needs Linux on x86-64 with an NVIDIA or AMD card")


def requirements(upstream: str) -> list[str]:
    """Upstream's requirements.txt without its extra mirrors and what a run never imports."""
    kept = []
    for raw in upstream.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line or line.startswith("-"):
            continue
        name = line.split("=")[0].split("<")[0].split(">")[0].split("[")[0].strip().lower()
        if name == "bpy":
            line = "bpy==4.2.0"          # 4.0 is gone from PyPI; paint only uses it to write the GLB
        if name not in SKIP:
            kept.append(REPLACED.get(name, line))
    return kept


def pip_commands(plan: dict, uv: str) -> list[list[str]]:
    pip = [uv, "pip", "install", "--python", str(python())]
    packages = (["-r", str(LOCK)] if plan["tag"] == "cu124"       # the lock was resolved for cu124
                else requirements((checkout() / "requirements.txt").read_text(encoding="utf-8")))
    return [
        [*pip, *BUILD_PINS],
        [*pip, f"torch=={plan['torch']}", f"torchvision=={plan['vision']}",
         "--index-url", gpu.TORCH_INDEX + plan["tag"]],
        [*pip, "--no-build-isolation", "setuptools<81", *packages],
        [*pip, "--no-build-isolation", str(checkout() / "hy3dpaint" / "custom_rasterizer")],
    ]


def _run(*argv, env: dict | None = None, cwd: Path | None = None) -> None:
    print("$ " + " ".join(str(a) for a in argv), flush=True)
    subprocess.run([str(a) for a in argv], check=True, env=env, cwd=cwd)


def _output(*argv) -> str:
    return subprocess.run([str(a) for a in argv], check=True, capture_output=True, text=True).stdout.strip()


def _fetch(repo: str, revision: str, patterns: list[str], env: dict, into: Path | None = None) -> None:
    where = f", local_dir={str(into)!r}" if into else ""
    _run(python(), "-u", "-c", "from huggingface_hub import snapshot_download; "
         f"snapshot_download({repo!r}, revision={revision!r}, allow_patterns={patterns!r}{where})", env=env)
    if not into:       # upstream asks for the repo without a revision: offline that reads refs/main
        ref = hf_home() / "hub" / ("models--" + repo.replace("/", "--")) / "refs" / "main"
        ref.parent.mkdir(parents=True, exist_ok=True)
        ref.write_text(revision, encoding="utf-8")


def setup() -> None:
    plan = route()
    git, uv = locate.find("git"), locate.find("uv")
    if not git or not uv:
        raise RuntimeError("git and uv are needed: install them first")
    source = checkout()
    if not (source / ".git").is_dir():
        source.mkdir(parents=True, exist_ok=True)
        _run(git, "init", "-q", source)
        _run(git, "-C", source, "fetch", "-q", "--depth", "1", UPSTREAM, COMMIT)
    _run(git, "-C", source, "checkout", "--force", "-q", COMMIT)
    if plan["vendor"] == "amd":
        patch_checkout(source)
    marker().unlink(missing_ok=True)
    env = {k: v for k, v in os.environ.items() if k not in ("VIRTUAL_ENV", "HF_HUB_OFFLINE")}
    if plan["vendor"] == "amd":
        env = gpu.rocm_env(env)
    if not python().is_file():
        _run(uv, "venv", "--python", PYTHON_VERSION, engine_dir() / ".venv", env=env)
    for command in pip_commands(plan, uv):
        _run(*command, env=env)
    # upstream's compile_mesh_painter.sh, asking the venv's own Python for pybind11
    includes = _output(python(), "-m", "pybind11", "--includes").split()
    suffix = _output(python(), "-c", "import sysconfig; print(sysconfig.get_config_var('EXT_SUFFIX'))")
    _run("c++", "-O3", "-Wall", "-shared", "-std=c++11", "-fPIC", *includes, "mesh_inpaint_processor.cpp",
         "-o", f"mesh_inpaint_processor{suffix}", cwd=source / "hy3dpaint" / "DifferentiableRenderer")
    env = {**env, "HF_HOME": str(hf_home())}
    env.pop("HF_HUB_CACHE", None)
    print(f"Downloading the weights ({DOWNLOAD_GB:g} GB)", flush=True)
    _fetch(HUNYUAN_REPO, HUNYUAN_REVISION, SHAPE_PATTERNS, env, shape_models() / HUNYUAN_REPO)
    _fetch(HUNYUAN_REPO, HUNYUAN_REVISION, PAINT_PATTERNS, env)
    _fetch(DINO_REPO, DINO_REVISION, DINO_FILES, env)
    if not realesrgan_setup.installed():
        realesrgan_setup.download()
    marker().write_text(json.dumps({"commit": COMMIT, **plan}) + "\n", encoding="utf-8")
    print(f"Hunyuan3D 2.1 is ready in {engine_dir()}", flush=True)
