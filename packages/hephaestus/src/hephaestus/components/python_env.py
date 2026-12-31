"""The AI Python environment the picture tools run in, and its packages."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from hephaestus import locate
from hephaestus.components.model import Component, Recipe
from hephaestus.lib.ai_env import ai_env_dir, mlx_venv_python


# import name -> pip name, for the AI environment the picture tools run in.
PYTHON = {"numpy": "numpy", "PIL": "pillow", "scipy": "scipy", "cv2": "opencv-python-headless",
          "torch": "torch", "diffusers": "diffusers", "accelerate": "accelerate", "transformers": "transformers", "timm": "timm", "kornia": "kornia",
          "mflux": "mflux", "huggingface_hub": "huggingface_hub", "trimesh": "trimesh", "rtree": "rtree"}
if sys.platform != "darwin":
    del PYTHON["mflux"]                # runs on Apple's MLX only
AI_PYTHON_VERSION = "3.12"             # for a new environment; an existing one is kept as it is


def ai_python() -> str | None:
    exe = mlx_venv_python()
    return None if exe == "python" else exe        # never the system's own Python


def venv_command() -> list[str]:
    uv = locate.find("uv", env_var="APOLLO_UV")
    if uv:
        return [uv, "venv", "--seed", "--python", AI_PYTHON_VERSION, str(ai_env_dir())]
    return [sys.executable, "-m", "venv", str(ai_env_dir())]


def python_env() -> Component:
    exe = ai_python()
    folder = ai_env_dir()
    taken = exe is None and folder.exists() and any(folder.iterdir())
    return Component("python-env", "AI Python environment", "python", "a separate Python for the picture tools",
                     "Python: PSF License", "https://www.python.org/", None, exe is not None,
                     str(Path(exe).parent.parent if exe else folder),
                     missing="" if exe else "not created", installable=exe is None and not taken,
                     hint=f"{folder} exists but holds no Python: move it away first." if taken else "",
                     command="" if exe else " ".join(venv_command()))


def missing_python() -> list[str] | None:
    """Packages the AI environment lacks, or None when there is no such environment."""
    exe = ai_python()
    if not exe:
        return None
    code = f"import importlib.util as u; print(','.join(m for m in {list(PYTHON)!r} if not u.find_spec(m)))"
    try:
        done = subprocess.run([exe, "-c", code], capture_output=True, text=True, timeout=60, check=True)
    except (OSError, subprocess.SubprocessError):
        return None
    return [PYTHON[m] for m in done.stdout.strip().split(",") if m]


def python_packages() -> Component:
    missing = missing_python()
    return Component("python-packages", "AI Python packages", "python",
                     "what the picture tools run on: " + ", ".join(PYTHON.values()), "each package's own",
                     "https://pypi.org", None, missing == [], ai_python() or "", None, ["python-env"],
                     "no AI environment" if missing is None else ", ".join(missing),
                     installable=missing != [])


def _install_packages(c: Component) -> list[str]:
    uv = locate.find("uv", env_var="APOLLO_UV")
    pip = [uv, "pip", "install", "--python", mlx_venv_python()] if uv else [
        mlx_venv_python(), "-m", "pip", "install"]
    return [*pip, *(missing_python() or [])]


RECIPES = {
    "python-env": Recipe(lambda c: venv_command()),
    "python-packages": Recipe(_install_packages),
}


# (place on the Downloads tab, what makes the row)
ROWS = ((1500, python_env), (1510, python_packages))


# (place on the Downloads tab, what makes the row)
ROWS = ((1500, python_env), (1510, python_packages))
