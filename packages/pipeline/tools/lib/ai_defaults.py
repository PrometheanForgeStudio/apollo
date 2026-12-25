"""
Default locations for AI tools and models.

Policy (2026-12-15): every AI tool/model lives in its own DEFAULT folder.
We never invent a private models folder (e.g. ``~/models``) and never
redirect a tool at one. Overrides exist only so a relocated checkout still
works; they are not used to move models around.

Default locations on this machine:

- Hugging Face cache      : ``~/.cache/huggingface/hub``  (HF_HOME unset)
- rembg / u2net models    : ``~/.u2net``                  (U2NET_HOME unset)
- rapid-mlx / mflux       : ``~/.venv/mlx315/bin``        (the MLX venv)
- SkinTokens auto-rig     : blender-kiln ``autorig.py`` (``APOLLO_AUTORIG_PY`` overrides);
                            checkpoints cached by it under
                            ``~/.cache/blender-kiln/skintokens``
- ACE-Step 1.5 (music)    : ``~/ACE-Step-1.5`` (``APOLLO_ACESTEP_DIR`` overrides),
                            weights in its own ``checkpoints/``
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path

__all__ = [
    "hf_home",
    "hf_hub_cache",
    "hf_snapshot",
    "default_ai_env",
    "rapid_mlx_bin",
    "mflux_bin",
    "autorig_py",
    "acestep_dir",
]


def hf_home() -> Path:
    """Default Hugging Face home: ~/.cache/huggingface (HF_HOME respected if set by the user shell)."""
    return Path(os.environ.get("HF_HOME", Path.home() / ".cache" / "huggingface")).expanduser()


def hf_hub_cache() -> Path:
    return hf_home() / "hub"


def hf_snapshot(repo_id: str, revision: str = "main") -> Path | None:
    """Resolve an HF repo id to its snapshot dir in the default cache, or None if not downloaded."""
    repo_dir = hf_hub_cache() / ("models--" + repo_id.replace("/", "--"))
    snapshots = repo_dir / "snapshots"
    if not snapshots.is_dir():
        return None
    ref = repo_dir / "refs" / revision
    if ref.is_file():
        target = snapshots / ref.read_text(encoding="utf-8").strip()
        if target.is_dir():
            return target
    children = [p for p in snapshots.iterdir() if p.is_dir()]
    return children[0] if len(children) == 1 else None


def default_ai_env(extra: dict[str, str] | None = None) -> dict[str, str]:
    """Environment for AI subprocesses: HF_HOME/U2NET_HOME removed, so the default model folders apply."""
    env = os.environ.copy()
    env.pop("HF_HOME", None)
    env.pop("U2NET_HOME", None)
    if extra:
        env.update(extra)
    return env


def ai_env_dir() -> Path:
    """The Python environment the picture tools run in (``APOLLO_AI_ENV`` overrides)."""
    return Path(os.environ.get("APOLLO_AI_ENV", Path.home() / ".venv" / "mlx315")).expanduser()


def _mlx_bin(name: str) -> str:
    found = shutil.which(name)
    if found:
        return found
    for candidate in (ai_env_dir() / "bin" / name, ai_env_dir() / "Scripts" / f"{name}.exe"):
        if candidate.exists():
            return str(candidate)
    return name


def rapid_mlx_bin() -> str:
    return _mlx_bin("rapid-mlx")


def mflux_bin(binary: str = "mflux-generate-flux2") -> str:
    return _mlx_bin(binary)


def mlx_venv_python() -> str:
    """The MLX venv python (torch/transformers/timm/kornia live here)."""
    exe = shutil.which("mlx-python")
    if exe:
        return exe
    for candidate in (ai_env_dir() / "bin" / "python", ai_env_dir() / "Scripts" / "python.exe"):
        if candidate.exists():
            return str(candidate)
    return "python"


def autorig_py() -> Path:
    """blender-kiln SkinTokens auto-rigger (checkpoints: ~/.cache/blender-kiln/skintokens)."""
    override = os.environ.get("APOLLO_AUTORIG_PY")
    if override:
        return Path(override).expanduser()
    skill = Path.home() / ".claude" / "skills" / "blender-kiln" / "plugin" / "tools" / "autorig.py"
    if skill.is_file():
        return skill
    try:
        return kiln_tools() / "autorig.py"
    except RuntimeError:
        return skill


def kiln_home() -> Path:
    """Where Apollo keeps the blender-kiln it downloads itself (``APOLLO_KILN_HOME`` overrides)."""
    return Path(os.environ.get("APOLLO_KILN_HOME", Path.home() / "apollo" / "tools" / "blender-kiln")).expanduser()


def kiln_tools() -> Path:
    """blender-kiln's tools: APOLLO_KILN_DIR, the skill folder, or the newest installed plugin."""
    override = os.environ.get("APOLLO_KILN_DIR")
    home = Path.home() / ".claude"
    folders = [Path(override).expanduser()] if override else [
        home / "skills" / "blender-kiln",
        *sorted((home / "plugins" / "cache" / "blender-kiln" / "blender-kiln").glob("*"),
                key=lambda p: [int(n) if n.isdigit() else 0 for n in p.name.split(".")], reverse=True),
        kiln_home() / "plugin"]
    for folder in folders:
        if (folder / "tools" / "review_sheet.py").exists():
            return folder / "tools"
    raise RuntimeError("blender-kiln was not found: install the plugin, or set APOLLO_KILN_DIR to its folder")


def acestep_dir() -> Path:
    """The ACE-Step 1.5 checkout, with its own .venv and checkpoints/."""
    return Path(os.environ.get("APOLLO_ACESTEP_DIR", Path.home() / "ACE-Step-1.5")).expanduser()
