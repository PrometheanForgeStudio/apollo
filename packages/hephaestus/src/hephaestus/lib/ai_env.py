"""The Python environment models run in, and its programs."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

__all__ = ["ai_env_dir", "mlx_bin", "mlx_venv_python"]


def ai_env_dir() -> Path:
    """The Python environment the picture tools run in (``APOLLO_AI_ENV`` overrides)."""
    return Path(os.environ.get("APOLLO_AI_ENV", Path.home() / ".venv" / "mlx315")).expanduser()


def mlx_bin(name: str) -> str:
    found = shutil.which(name)
    if found:
        return found
    for candidate in (ai_env_dir() / "bin" / name, ai_env_dir() / "Scripts" / f"{name}.exe"):
        if candidate.exists():
            return str(candidate)
    return name


def mlx_venv_python() -> str:
    """The MLX venv python (torch/transformers/timm/kornia live here)."""
    exe = shutil.which("mlx-python")
    if exe:
        return exe
    for candidate in (ai_env_dir() / "bin" / "python", ai_env_dir() / "Scripts" / "python.exe"):
        if candidate.exists():
            return str(candidate)
    return "python"
