"""
Default locations for AI tools and models.

Policy (2026-12-15): every AI tool/model lives in its own DEFAULT folder.
We never invent a private models folder (e.g. ``~/models``) and never
redirect a tool at one. Overrides exist only so a relocated checkout still
works; they are not used to move models around.

Default locations on this machine:

- Hugging Face cache      : ``~/.cache/huggingface/hub``  (HF_HOME unset)
- rembg / u2net models    : ``~/.u2net``                  (U2NET_HOME unset)
- AssetFurnace (3D lab)   : ``~/assetfurnace``            (``APOLLO_ASSETFURNACE_DIR`` overrides)
    - Pixal3D weights     : ``~/assetfurnace/vendor/pixal3d-cpp/models/pixal3d-sv``
    - trellis-cli binary  : ``~/assetfurnace/vendor/pixal3d-cpp/build/trellis-cli``
- rapid-mlx / mflux       : ``~/.venv/mlx315/bin``        (the MLX venv)
- SkinTokens auto-rig     : blender-kiln ``autorig.py`` (``APOLLO_AUTORIG_PY`` overrides);
                            checkpoints cached by it under
                            ``~/.cache/blender-kiln/skintokens``
- ACE-Step 1.5 (music)    : ``~/ACE-Step-1.5`` (``APOLLO_ACESTEP_DIR`` overrides),
                            weights in its own ``checkpoints/``

AssetFurnace caveat — why ``default_ai_env()`` exists:
AssetFurnace's ``models_home`` layer can redirect *everything* to one
"models folder" chosen in its Setup page (env ``ASSETFURNACE_MODELS`` or
the saved file ``~/assetfurnace/output/.models-folder``). When set,
``HF_HOME`` becomes ``<folder>/huggingface``, ``U2NET_HOME`` becomes
``<folder>/u2net``, and vendor model sets (Pixal3D etc.) move to
``<folder>/<route>``. That is convenient inside the AssetFurnace viewer,
but from this repo it silently splits the model cache in two.

``default_ai_env()`` pins ``ASSETFURNACE_MODELS=""`` for child processes —
per ``models_home.chosen()`` the empty env value wins over the saved
setting and means "the usual places" — and drops ``HF_HOME`` /
``U2NET_HOME`` so the libraries' own defaults apply. Use it for every
AI subprocess spawned by the pipelines.
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path

__all__ = [
    "hf_home",
    "hf_hub_cache",
    "hf_snapshot",
    "assetfurnace_dir",
    "default_ai_env",
    "rapid_mlx_bin",
    "mflux_bin",
    "pixal3d_models_dir",
    "pixal3d_cli",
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


def assetfurnace_dir() -> Path:
    """The AssetFurnace / image-to-3D lab checkout (default: ~/assetfurnace)."""
    override = os.environ.get("APOLLO_ASSETFURNACE_DIR")
    return Path(override).expanduser() if override else Path.home() / "assetfurnace"


def default_ai_env(extra: dict[str, str] | None = None) -> dict[str, str]:
    """Environment for AI subprocesses: default model folders, no AssetFurnace redirect.

    Pins ASSETFURNACE_MODELS="" (AssetFurnace's "usual places": default HF
    cache, ~/.u2net, vendor/<route>/models) and removes HF_HOME/U2NET_HOME
    so huggingface_hub / rembg fall back to their own defaults.
    """
    env = os.environ.copy()
    env["ASSETFURNACE_MODELS"] = ""
    env.pop("HF_HOME", None)
    env.pop("U2NET_HOME", None)
    if extra:
        env.update(extra)
    return env


def _mlx_bin(name: str) -> str:
    found = shutil.which(name)
    if found:
        return found
    candidate = Path.home() / ".venv" / "mlx315" / "bin" / name
    return str(candidate) if candidate.exists() else name


def rapid_mlx_bin() -> str:
    return _mlx_bin("rapid-mlx")


def mflux_bin(binary: str = "mflux-generate-flux2") -> str:
    return _mlx_bin(binary)


def mlx_venv_python() -> str:
    """The MLX venv python (torch/transformers/timm/kornia live here)."""
    exe = shutil.which("mlx-python")
    if exe:
        return exe
    candidate = Path.home() / ".venv" / "mlx315" / "bin" / "python"
    return str(candidate) if candidate.exists() else "python"


def pixal3d_models_dir() -> Path:
    """Pixal3D single-view weight set, at AssetFurnace's default vendor location."""
    return assetfurnace_dir() / "vendor" / "pixal3d-cpp" / "models" / "pixal3d-sv"


def pixal3d_cli() -> Path:
    return assetfurnace_dir() / "vendor" / "pixal3d-cpp" / "build" / "trellis-cli"


def autorig_py() -> Path:
    """blender-kiln SkinTokens auto-rigger (checkpoints: ~/.cache/blender-kiln/skintokens)."""
    override = os.environ.get("APOLLO_AUTORIG_PY")
    if override:
        return Path(override).expanduser()
    return Path.home() / ".claude" / "skills" / "blender-kiln" / "plugin" / "tools" / "autorig.py"


def kiln_tools() -> Path:
    """blender-kiln's tools: APOLLO_KILN_DIR, the skill folder, or the newest installed plugin."""
    override = os.environ.get("APOLLO_KILN_DIR")
    home = Path.home() / ".claude"
    folders = [Path(override).expanduser()] if override else [
        home / "skills" / "blender-kiln",
        *sorted((home / "plugins" / "cache" / "blender-kiln" / "blender-kiln").glob("*"),
                key=lambda p: [int(n) if n.isdigit() else 0 for n in p.name.split(".")], reverse=True)]
    for folder in folders:
        if (folder / "tools" / "review_sheet.py").exists():
            return folder / "tools"
    raise RuntimeError("blender-kiln was not found: install the plugin, or set APOLLO_KILN_DIR to its folder")


def acestep_dir() -> Path:
    """The ACE-Step 1.5 checkout, with its own .venv and checkpoints/."""
    return Path(os.environ.get("APOLLO_ACESTEP_DIR", Path.home() / "ACE-Step-1.5")).expanduser()
