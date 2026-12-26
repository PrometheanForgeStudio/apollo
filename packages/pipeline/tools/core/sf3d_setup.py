"""Set up Stable Fast 3D (Stability AI): its code, its two compiled extensions and its weights.

    python -m tools.core.sf3d_setup --yes      (in packages/pipeline, after agreeing to the licence)

Apple Silicon, or Linux with an AMD card (ROCm). Needs git, uv, Homebrew's libomp on a Mac,, and a Hugging Face login that has been
granted the gated stabilityai/stable-fast-3d repository (accept it on the model's page, then
`hf auth login`). The Metal and ROCm fixes are adapted from image-to-3dlab's patch_sf3d_mps_queue.py and patch_sf3d_linux.py
(Apache-2.0, commit 019edc4).
"""

from __future__ import annotations

import argparse
import os
import platform
import subprocess
import sys
from pathlib import Path

from tools.core import gpu, locate, optin
from tools.lib.ai_defaults import hf_hub_cache

UPSTREAM = "https://github.com/Stability-AI/stable-fast-3d.git"
COMMIT = "ff21fc491b4dc5314bf6734c7c0dabd86b5f5bb2"
# (repo, revision, files, GB). The first is gated.
WEIGHTS = (
    ("stabilityai/stable-fast-3d", "f0c9a8ffd62cb1bbc8a7a53c9f87a0be1b6be778",
     ("config.yaml", "model.safetensors"), 3.75),
    ("facebook/dinov2-large", "47b73eefe95e8d44ec3623f8890bd894b6ea2d6c", ("config.json", "model.safetensors"), 1.13),
    ("laion/CLIP-ViT-B-32-laion2B-s34B-b79K", "1a25a446712ba5ee05982a381eed697ef9b435cf",
     ("open_clip_pytorch_model.bin",), 0.61),
)
DOWNLOAD_GB = 6.5       # the weights, and the Python environment
BAKER = "texture_baker/texture_baker/csrc/baker_kernel.mm"
PATCHED = "apollo: fetch the command buffer on the MPS stream's own queue"
_OLD = """\
            // Get a reference to the command buffer for the MPS stream.
            id<MTLCommandBuffer> commandBuffer = torch::mps::get_command_buffer();
            TORCH_CHECK(commandBuffer, "Failed to retrieve command buffer reference");

            // Get a reference to the dispatch queue for the MPS stream, which encodes the synchronization with the CPU.
            dispatch_queue_t serialQueue = torch::mps::get_dispatch_queue();

            dispatch_sync(serialQueue, ^(){
"""
_NEW = f"""\
            // Get a reference to the dispatch queue for the MPS stream, which encodes the synchronization with the CPU.
            dispatch_queue_t serialQueue = torch::mps::get_dispatch_queue();

            dispatch_sync(serialQueue, ^(){{
                // {PATCHED}.
                // Current PyTorch asserts it there; fetched outside, the run died with SIGTRAP.
                id<MTLCommandBuffer> commandBuffer = torch::mps::get_command_buffer();
                TORCH_CHECK(commandBuffer, "Failed to retrieve command buffer reference");
"""


# ROCm leaves CUDA_HOME empty, so upstream silently builds a CPU-only baker; and its requirements pull
# onnxruntime-gpu, a CUDA wheel that cannot load on an AMD card.
ROCM_PATCHES = (
    ("texture_baker/setup.py", "    use_cuda = use_cuda and CUDA_HOME is not None",
     "    use_cuda = use_cuda and (CUDA_HOME is not None or torch.version.hip is not None)",
     "torch.version.hip is not None"),
    ("requirements.txt", "rembg[gpu]==2.0.57; sys_platform != 'darwin'",
     "rembg[cpu]==2.0.69; sys_platform != 'darwin'", "rembg[cpu]==2.0.69"),
)


def patch_rocm(source: Path) -> None:
    for name, anchor, replacement, proof in ROCM_PATCHES:
        text = (source / name).read_text(encoding="utf-8")
        if proof in text:
            continue
        if anchor not in text:
            raise RuntimeError(f"{name} no longer matches the ROCm fix; check the pinned commit")
        (source / name).write_text(text.replace(anchor, replacement), encoding="utf-8")


def platform_name() -> str | None:
    """"mac" or "rocm" where Apollo can set it up."""
    if sys.platform == "darwin":
        return "mac" if platform.machine() == "arm64" else None
    return "rocm" if gpu.linux_vendor() == "amd" else None


def engine_dir() -> Path:
    override = os.environ.get("APOLLO_SF3D_DIR")
    return Path(override).expanduser() if override else Path.home() / "apollo" / "engines" / "stable-fast-3d"


def code_dir() -> Path:
    return engine_dir() / "source"


def python() -> Path:
    return engine_dir() / ".venv" / "bin" / "python"


def snapshot(repo: str, revision: str) -> Path:
    return hf_hub_cache() / ("models--" + repo.replace("/", "--")) / "snapshots" / revision


def ready_marker() -> Path:
    return engine_dir() / ".ready"       # written only after the extensions built and the weights arrived


def missing() -> list[str]:
    out = [] if ready_marker().is_file() and python().is_file() else ["code and Python environment"]
    out += [f"{repo} weights" for repo, revision, files, _ in WEIGHTS
            if not all((snapshot(repo, revision) / f).is_file() for f in files)]
    return out


def patch_baker(source: str) -> str:
    """The Metal baker's fix, applied to baker_kernel.mm (once per kernel). Idempotent."""
    if PATCHED in source:
        return source
    if source.count(_OLD) != 2:
        raise RuntimeError("baker_kernel.mm no longer matches the Metal fix; check the pinned commit")
    return source.replace(_OLD, _NEW)


def _run(*argv: str | os.PathLike, env: dict | None = None, cwd: Path | None = None) -> None:
    print("$ " + " ".join(str(a) for a in argv), flush=True)
    subprocess.run([str(a) for a in argv], check=True, env=env, cwd=cwd)


def setup() -> None:
    if not optin.accepted("sf3d"):
        raise RuntimeError("Stable Fast 3D is off: agree to its licence first "
                           "(python -m tools component accept sf3d --country <code> --yes)")
    target = platform_name()
    if target is None:
        raise RuntimeError("Apollo sets Stable Fast 3D up on Apple Silicon and on Linux with an AMD card")
    if target == "mac" and not Path("/opt/homebrew/opt/libomp").exists():
        raise RuntimeError("its Metal texture baker needs libomp: brew install libomp")
    torch_build = gpu.rocm_torch(gpu.rocm_version()) if target == "rocm" else None
    if target == "rocm" and not (torch_build and gpu.hipcc() and gpu.gfx_targets()):
        raise RuntimeError("install ROCm 6.2 to 7.2 with hipcc: the texture baker is compiled for your card")
    git, uv = locate.find("git"), locate.find("uv")
    if not git or not uv:
        raise RuntimeError("git and uv are needed: install them first")
    source = code_dir()
    if not (source / ".git").is_dir():
        source.mkdir(parents=True, exist_ok=True)
        _run(git, "init", "-q", source)
        _run(git, "-C", source, "fetch", "-q", "--depth", "1", UPSTREAM, COMMIT)
    _run(git, "-C", source, "checkout", "--force", "-q", COMMIT)
    env = {k: v for k, v in os.environ.items() if k not in ("VIRTUAL_ENV", "HF_HUB_OFFLINE")}
    if target == "mac":
        baker = source / BAKER
        baker.write_text(patch_baker(baker.read_text(encoding="utf-8")), encoding="utf-8")
        env.update(USE_CUDA="0", USE_METAL="1")
    else:
        patch_rocm(source)
        env = {**gpu.rocm_env(env), "USE_CUDA": "1", "USE_METAL": "0"}
    if not python().is_file():
        _run(uv, "venv", "--seed", "--python", "3.11", engine_dir() / ".venv", env=env)
    pip = [uv, "pip", "install", "--python", python()]
    _run(*pip, "setuptools<81", "wheel", env=env)
    if torch_build:       # first, so the ROCm build wins over PyPI's CUDA one
        tag, torch, vision = torch_build
        _run(*pip, f"torch=={torch}", f"torchvision=={vision}", "--index-url", gpu.TORCH_INDEX + tag, env=env)
    _run(*pip, "--no-build-isolation", "-r", "requirements.txt", env=env, cwd=source)
    for repo, revision, files, size in WEIGHTS:
        print(f"Downloading {repo} ({size:g} GB)", flush=True)
        code = ("from huggingface_hub import snapshot_download; "
                f"snapshot_download({repo!r}, revision={revision!r}, allow_patterns={list(files)!r})")
        _run(python(), "-u", "-c", code, env=env)
    ready_marker().write_text(COMMIT + "\n", encoding="utf-8")
    left = missing()
    if left:
        raise RuntimeError("still missing: " + ", ".join(left))
    print(f"Stable Fast 3D is ready in {engine_dir()}", flush=True)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--yes", action="store_true", help=f"download about {DOWNLOAD_GB:g} GB without asking")
    if not ap.parse_args().yes:
        print(f"This downloads about {DOWNLOAD_GB:g} GB. Run again with --yes to agree.")
        return 1
    try:
        setup()
    except (RuntimeError, subprocess.CalledProcessError) as e:
        print(f"error: {e}", file=sys.stderr)
        if isinstance(e, subprocess.CalledProcessError):
            print("If Hugging Face refused access: accept the licence on the stabilityai/stable-fast-3d page, "
                  "then run `hf auth login`.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
