"""Which GPU toolchain a Linux machine has, and which PyTorch build matches it.

Adapted from image-to-3dlab's host.py (Apache-2.0, commit 019edc4).
"""

from __future__ import annotations

import os
import platform
import re
import shutil
import subprocess
from pathlib import Path

TORCH_INDEX = "https://download.pytorch.org/whl/"
# (minimum ROCm, index tag, torch, torchvision), newest first. The pairs are what each index publishes.
ROCM_TORCH = (((7, 2), "rocm7.2", "2.14.1", "0.29.1"), ((7, 1), "rocm7.1", "2.13.0", "0.28.0"),
              ((7, 0), "rocm7.0", "2.10.0", "0.25.0"), ((6, 4), "rocm6.4", "2.9.1", "0.24.1"),
              ((6, 3), "rocm6.3", "2.9.1", "0.24.1"), ((6, 2), "rocm6.2", "2.5.1", "0.20.1"))
_APU_UUID = "GPU-XX"       # what rocminfo prints for an integrated GPU


def _out(*argv: str) -> str:
    try:
        done = subprocess.run(argv, capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.SubprocessError):
        return ""
    return done.stdout if done.returncode == 0 else ""


def linux_vendor() -> str | None:
    """"nvidia" or "amd" on 64-bit x86 Linux, else None."""
    if platform.system() != "Linux" or platform.machine().lower() != "x86_64":
        return None
    if shutil.which("nvidia-smi"):
        return "nvidia"
    if shutil.which("rocminfo") or shutil.which("hipcc") or Path("/opt/rocm").is_dir():
        return "amd"
    return None


def find(name: str, default: str) -> str | None:
    return shutil.which(name) or (default if Path(default).exists() else None)


def _version(text: str, pattern: str) -> tuple[int, int] | None:
    match = re.search(pattern, text)
    return (int(match[1]), int(match[2])) if match else None


def driver_cuda() -> tuple[int, int] | None:
    """The newest CUDA the installed driver supports."""
    return _version(_out("nvidia-smi"), r"CUDA (?:UMD )?Version:\s*(\d+)\.(\d+)")


def compute_capability() -> str | None:
    match = re.match(r"\s*(\d+)\.(\d+)", _out("nvidia-smi", "--query-gpu=compute_cap", "--format=csv,noheader"))
    return f"{match[1]}{match[2]}" if match else None


def nvcc_version() -> tuple[int, int] | None:
    nvcc = find("nvcc", "/usr/local/cuda/bin/nvcc")
    return _version(_out(nvcc, "--version"), r"release\s+(\d+)\.(\d+)") if nvcc else None


def hipcc() -> str | None:
    return find("hipcc", "/opt/rocm/bin/hipcc")


def rocm_version() -> tuple[int, int] | None:
    try:
        text = Path("/opt/rocm/.info/version").read_text(encoding="utf-8")
    except OSError:
        tool = shutil.which("hipconfig")
        text = _out(tool, "--version") if tool else ""
    return _version(text.strip(), r"^(\d+)\.(\d+)")


def gfx_targets(rocminfo: str | None = None) -> list[str]:
    """What to compile GPU kernels for. An integrated GPU is left out when there is a card."""
    text = _out(find("rocminfo", "/opt/rocm/bin/rocminfo") or "rocminfo") if rocminfo is None else rocminfo
    agents, name, uuid = [], "", ""
    for line in (raw.strip() for raw in text.splitlines()):
        if match := re.match(r"Name:\s+(gfx[0-9a-f]+)\b", line):
            name, uuid = match[1], ""
        elif match := re.match(r"Uuid:\s+(\S+)", line):
            uuid = match[1]
        elif re.match(r"Device Type:\s+GPU", line):
            if name:
                agents.append((name, uuid))
            name = uuid = ""
    cards = [n for n, u in agents if u != _APU_UUID]
    return list(dict.fromkeys(cards or [n for n, _ in agents]))


def rocm_torch(version: tuple[int, int] | None) -> tuple[str, str, str] | None:
    """(index tag, torch, torchvision) for this ROCm runtime."""
    return next(((tag, t, v) for minimum, tag, t, v in ROCM_TORCH if version and version >= minimum), None)


def rocm_env(base: dict[str, str] | None = None) -> dict[str, str]:
    """An environment that compiles HIP kernels for this machine's card."""
    env = dict(os.environ if base is None else base)
    compiler, targets = hipcc(), gfx_targets()
    if targets:
        env["PYTORCH_ROCM_ARCH"] = ",".join(targets)
    if compiler:
        env["ROCM_HOME"] = str(Path(compiler).resolve().parent.parent)
        env["PATH"] = os.pathsep.join([str(Path(compiler).parent), env.get("PATH", "")])
    return env
