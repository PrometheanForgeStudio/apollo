"""Set up ACE-Step 1.5 for Apollo: its source, its own Python environment and its weights.

    python -m tools.core.acestep_setup            # says what it needs, then asks
    python -m tools.core.acestep_setup --yes      # agreed beforehand

The source commit and the weight revision are pinned. A checkout that is already there (at
~/ACE-Step-1.5, or APOLLO_ACESTEP_DIR) is used as it is: only what it lacks is added.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

from tools.core import locate
from tools.lib.ai_defaults import acestep_dir

REPO = "https://github.com/ACE-Music/ACE-Step-1.5"
COMMIT = "dce621408bee8c31b4fcf4811682eb9359e1bc94"
WEIGHTS_REPO = "ACE-Step/Ace-Step1.5"
WEIGHTS_REVISION = "19671f406d603126926c1b7e2adc169acbcade22"
WEIGHTS_GB = 10.1
DOWNLOAD_GB = 11.5          # weights plus the Python packages
MARKER = ".apollo-installed"
PLANNER = "acestep-5Hz-lm-1.7B"
# Folder under checkpoints/ -> a file that shows it is complete.
WEIGHTS = {"acestep-v15-turbo": "model.safetensors", "vae": "diffusion_pytorch_model.safetensors",
           "Qwen3-Embedding-0.6B": "model.safetensors", PLANNER: "model.safetensors"}


def python() -> Path:
    venv = acestep_dir() / ".venv"
    return venv / "Scripts" / "python.exe" if os.name == "nt" else venv / "bin" / "python"


def missing(planner: bool = True) -> list[str]:
    """What is not there. Repainting a track needs no song planner (`planner=False`)."""
    root = acestep_dir()
    if not (root / "acestep" / "inference.py").is_file():
        return ["ACE-Step is not installed"]
    out = [] if python().is_file() else ["its Python environment is not set up"]
    gone = [name for name, probe in WEIGHTS.items() if (planner or name != PLANNER)
            and not (root / "checkpoints" / name / probe).is_file()]
    return out + ([f"weights not downloaded: {', '.join(gone)}"] if gone else [])


def install() -> None:
    root = acestep_dir()
    git = locate.find("git", env_var="APOLLO_GIT")
    uv = locate.find("uv", env_var="APOLLO_UV")
    if not uv:
        raise RuntimeError("install uv first")
    if not (root / "acestep" / "inference.py").is_file():
        if not git:
            raise RuntimeError("install git first")
        if root.exists() and any(root.iterdir()) and not (root / MARKER).is_file():
            raise RuntimeError(f"{root} exists and is not an ACE-Step checkout: move it away first")
        root.mkdir(parents=True, exist_ok=True)
        (root / MARKER).write_text(COMMIT, encoding="utf-8")
        for args in (["init", "-q"], ["fetch", "--depth", "1", REPO, COMMIT], ["checkout", "-q", "FETCH_HEAD"]):
            subprocess.run([git, "-C", str(root), *args], check=True)
    env = {k: v for k, v in os.environ.items() if k not in ("VIRTUAL_ENV", "HF_HOME", "HF_HUB_OFFLINE")}
    if not python().is_file():
        subprocess.run([uv, "sync", "--frozen"], cwd=root, env=env, check=True)
    gone = [name for name, probe in WEIGHTS.items() if not (root / "checkpoints" / name / probe).is_file()]
    if gone:
        code = ("import sys; from huggingface_hub import snapshot_download; "
                f"snapshot_download({WEIGHTS_REPO!r}, revision={WEIGHTS_REVISION!r}, local_dir=sys.argv[1], "
                "allow_patterns=[n + '/*' for n in sys.argv[2:]] + ['config.json'])")
        subprocess.run([str(python()), "-c", code, str(root / "checkpoints"), *gone], env=env, check=True)
    if missing():
        raise RuntimeError("; ".join(missing()))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--yes", action="store_true", help="agreed to the download beforehand")
    args = ap.parse_args()
    if not missing():
        print(f"ACE-Step is ready in {acestep_dir()}")
        return
    print(f"ACE-Step 1.5 into {acestep_dir()}: {'; '.join(missing())}\n"
          f"Source {REPO} at {COMMIT[:7]} (MIT); weights {WEIGHTS_REPO} (MIT), {WEIGHTS_GB:g} GB; "
          f"about {DOWNLOAD_GB:g} GB in all.")
    if not args.yes and input("Download and install? [y/N] ").strip().lower() != "y":
        sys.exit("Nothing downloaded.")
    install()
    print("ACE-Step is ready.")


if __name__ == "__main__":
    main()
