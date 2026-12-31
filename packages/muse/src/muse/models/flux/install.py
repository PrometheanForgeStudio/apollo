"""FLUX.2 Klein for machines without MLX: stable-diffusion.cpp and GGUF weights (all Apache-2.0).

    python -m tools.core.sdcpp_setup --yes [--light]      (in packages/pipeline)

The engine is one release of leejet/stable-diffusion.cpp (MIT), and every download is checked
against its SHA-256. The pins are adapted from image-to-3dlab's bootstrap_qwen_image.py and
bootstrap_flux_image.py (Apache-2.0, commit 019edc4). --light fetches the 4-bit files, which
need about 5 GB of memory for a picture instead of 9.
"""

from __future__ import annotations

import argparse
import os
import platform
import shutil
import stat
import sys
import zipfile
from pathlib import Path

from hephaestus import optin
from muse.models.pixal3d import install as pixal3d_setup

TAG = "master-975-95b3090"
RELEASES = f"https://github.com/leejet/stable-diffusion.cpp/releases/download/{TAG}/"
# (system, machine, gpu): the archives to unpack, each with its SHA-256.
_WINDOWS = (("sd-master-95b3090-bin-win-cuda12-x64.zip",
             "b935f5902fbedefe6db0b68c8930ae3e7c0f3cc778bd5d501a3c7f7ee7336338"),
            ("cudart-sd-bin-win-cu12-x64.zip", "fe20366827d357c00797eebb58244dddab7fd9a348d70090c3871004c320f38d"))
BUILDS = {
    ("darwin", "arm64", "metal"): (("sd-master-95b3090-bin-Darwin-macOS-26.6.2-arm64.zip",
                                    "2edf5a21c4b73f448c3a02c87925283b77aa94f1859c0d8e649134da68b40813"),),
    ("windows", "amd64", "nvidia"): _WINDOWS,
    ("linux", "x86_64", "nvidia"): (("sd-master-95b3090-bin-Linux-Ubuntu-24.04-x86_64-vulkan.zip",
                                     "703f547a0bbe254979940ec6142a87b4af6acbc01d34e37358f4feabb430a225"),),
    ("linux", "x86_64", "amd"): (("sd-master-95b3090-bin-Linux-Ubuntu-24.04-x86_64-rocm-10.1.0.zip",
                                  "b0deb148e8f0c05c75b5c8b54876ff97f819e80f57fcf1398ebb5dbb727c7a16"),),
}
# (role, repo, revision, file, sha256, GB)
_VAE = ("vae", "Comfy-Org/Flux-2-Klein-4B", "533c4cbc3d3b89af1743d9466c434e89810391c0",
        "split_files/vae/flux2-vae.safetensors",
        "868fe7b343cc8f3a19dbcfcafbc3d5f888802be3f89bd81b65b3621a066ce8f3", 0.34)
_KLEIN = ("leejet/FLUX.2-klein-4B-GGUF", "3b1f5a9dc3abb32238b053aeb3d823c30afdacbd")
_QWEN3 = ("unsloth/Qwen3-4B-GGUF", "22c9fc8a8c7700b76a1789366280a6a5a1ad1120")
FULL = (("diffusion_model", *_KLEIN, "flux-2-klein-4b-Q8_0.gguf",
         "0bba6951258ec8f92d51114a8fa13e66828297bfff58a738f52729b3ef66fa28", 4.30),
        ("llm", *_QWEN3, "Qwen3-4B-Q8_0.gguf",
         "eed555233267a33c7e8ee31682762cc7751b3f6d224039086e0e846f05fffa5d", 4.28), _VAE)
LIGHT = (("diffusion_model", *_KLEIN, "flux-2-klein-4b-Q4_0.gguf",
          "d1023499ef3f2f82ff7c50e6778495195c1b6cc34835741778868428111f9ff4", 2.46),
         ("llm", *_QWEN3, "Qwen3-4B-Q4_K_M.gguf",
          "f6f851777709861056efcdad3af01da38b31223a3ba26e61a4f8bf3a2195813a", 2.50), _VAE)


# Qwen-Image 2.1 (Qwen Research License, approval needed). The last file is the vision projector its
# edits read the reference through. Pins from bootstrap_qwen_image.py.
_QWEN_LLM = ("Qwen/Qwen3-VL-8B-Instruct-GGUF", "f982a07559d4a2f6c8744d840bf6fccab30eea96")
QWEN = (("diffusion_model", "leejet/Qwen-Image-2.1-GGUF", "cc11433936a06e9765f7c0c0b1f0436cfd2b9856",
         "qwen_image_2.1-Q8_0.gguf", "f8b244b00937f0e444a40dbf7866460871b89b30142594973b6012d1b471dc0a", 7.69),
        ("llm", *_QWEN_LLM, "Qwen3VL-8B-Instruct-Q4_K_M.gguf",
         "67d1659bfe71b89d50b45a4ad1a9e5b997e5bb16ce5da66a6a6167abd569e9e2", 5.03),
        ("vae", "Comfy-Org/Qwen-Image-2.1", "ace0edeb3791a594ddfa36ed5f41a178a394e921",
         "vae/qwen_image_2.1_vae_bf16.safetensors",
         "bb21f7473051e1ac368515dd3f2e15cd44d7a11748ee8823e1ddca3e4876b7c9", 0.68),
        ("llm_vision", *_QWEN_LLM, "mmproj-Qwen3VL-8B-Instruct-Q8_0.gguf",
         "c6ba85508d82f42590e6eb77d5340369ab6fecf107a7561d809523d8aa5f3bfd", 0.75))


def gpu() -> str | None:
    if platform.system() == "Darwin":
        return "metal"
    if shutil.which("nvidia-smi"):
        return "nvidia"
    if shutil.which("rocm-smi") or shutil.which("hipcc") or Path("/opt/rocm").is_dir():
        return "amd"
    return None


def build() -> tuple | None:
    return BUILDS.get((platform.system().lower(), platform.machine().lower(), gpu()))


def folder() -> Path:
    override = os.environ.get("APOLLO_SDCPP_DIR")
    return Path(override).expanduser() if override else Path.home() / "apollo" / "engines" / "sdcpp"


def binary() -> Path | None:
    name = "sd-cli.exe" if sys.platform == "win32" else "sd-cli"
    return next((p for p in sorted(folder().rglob(name)) if p.is_file()), None) if folder().is_dir() else None


def _sets(model: str) -> tuple:
    return (QWEN,) if model == "qwen" else (FULL, LIGHT)


def path_of(name: str) -> Path:
    return folder() / "models" / Path(name).name


def weights(model: str = "flux") -> dict[str, Path] | None:
    """The files to draw with: for FLUX the full set when it is here, else the light one. None if incomplete."""
    for files in _sets(model):
        found = {role: path_of(name) for role, _, _, name, _, _ in files}
        if all(p.is_file() for p in found.values()):
            return found
    return None


def installed(model: str = "flux") -> bool:
    return binary() is not None and weights(model) is not None


def download_gb(light: bool = False, model: str = "flux") -> float:
    return round(sum(f[5] for f in (QWEN if model == "qwen" else LIGHT if light else FULL)), 1)


def remove_weights(model: str = "flux") -> None:
    """Delete one model's files; the engine and the other model stay."""
    for files in _sets(model):
        for f in files:
            path_of(f[3]).unlink(missing_ok=True)


def _unpack(archive: Path, into: Path) -> None:
    with zipfile.ZipFile(archive) as bundle:
        bundle.extractall(into)
        for info in bundle.infolist():
            # zipfile writes a stored link as a text file holding its target; make it a link again.
            if stat.S_ISLNK(info.external_attr >> 16):
                link = into / info.filename
                target = link.read_text(encoding="utf-8")
                link.unlink()
                link.symlink_to(target)


def download_engine() -> None:
    archives = build()
    if not archives:
        raise RuntimeError("stable-diffusion.cpp has no release build for this machine (Apple Silicon, "
                           "NVIDIA on Windows or Linux, AMD with ROCm on Linux)")
    folder().mkdir(parents=True, exist_ok=True)
    for name, sha256 in archives:
        archive = folder() / name
        pixal3d_setup.fetch(RELEASES + name, archive, sha256)
        _unpack(archive, folder())
        archive.unlink()
    found = binary()
    if found is None:
        raise RuntimeError("the release holds no sd-cli")
    found.chmod(found.stat().st_mode | 0o755)


def download_weights(light: bool = False, model: str = "flux") -> None:
    (folder() / "models").mkdir(parents=True, exist_ok=True)
    for _, repo, revision, name, sha256, _ in QWEN if model == "qwen" else LIGHT if light else FULL:
        pixal3d_setup.fetch(f"https://huggingface.co/{repo}/resolve/{revision}/{name}", path_of(name), sha256)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--yes", action="store_true", help="download without asking")
    ap.add_argument("--light", action="store_true", help="the 4-bit files, for 16 GB of memory or less")
    ap.add_argument("--qwen", action="store_true", help="Qwen-Image 2.1 instead (approve its licence first)")
    args = ap.parse_args()
    model = "qwen" if args.qwen else "flux"
    if args.qwen and not optin.accepted("qwen-image"):
        print("Approve the Qwen-Image licence first: Models & tools, Read terms.")
        return 1
    if not args.yes:
        what = "Qwen-Image 2.1 weights (Qwen Research License)" if args.qwen else "FLUX.2 Klein 4B weights (Apache-2.0)"
        print(f"This downloads stable-diffusion.cpp {TAG} (MIT) and {download_gb(args.light, model):g} GB of "
              f"{what}. Run again with --yes to agree.")
        return 1
    if binary() is None:
        download_engine()
    download_weights(args.light, model)
    print(f"ready: {binary()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
