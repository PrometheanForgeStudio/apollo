"""Set up MOSS-SoundEffect v2.0 for Apollo: its own Python environment and its weights.

    python -m tools.core.moss_setup            # says what it needs, then asks
    python -m tools.core.moss_setup --yes      # agreed beforehand

Apple Silicon only: it runs a community MLX port of OpenMOSS's model
(github.com/xocialize/moss-soundeffect-mlx, Apache-2.0). The port's commit, the package versions
(ai_scripts/moss/requirements.txt) and the weight revision are pinned.
"""

from __future__ import annotations

import argparse
import os
import platform
import subprocess
import sys
from pathlib import Path

from tools.core import locate
from tools.lib.ai_defaults import hf_hub_cache

PORT_REPO = "https://github.com/xocialize/moss-soundeffect-mlx"
PORT_COMMIT = "4e8e3e36d4d9c991d16a3e65a4b7099d406b9ed8"
WEIGHTS_REPO = "mlx-community/MOSS-SoundEffect-v2.0-4bit"
WEIGHTS_REVISION = "51d53e8b51bb5f7eff1ac28ca6faf8d14557dfcb"
WEIGHTS_GB = 6.4
DOWNLOAD_GB = 6.9          # weights plus the Python packages
REQUIREMENTS = Path(__file__).resolve().parent / "ai_scripts" / "moss" / "requirements.txt"
# Files that have to be there, under the weights' snapshot.
WEIGHTS = ("model_index.json", "mlx/dit.safetensors", "mlx/vae.safetensors", "tokenizer/tokenizer.json",
           "text_encoder/model-00001-of-00002.safetensors", "text_encoder/model-00002-of-00002.safetensors")


def env_dir() -> Path:
    return Path(os.environ.get("APOLLO_MOSS_ENV", Path.home() / "apollo" / "engines" / "moss-sfx")).expanduser()


def python() -> Path:
    return env_dir() / "bin" / "python"


def weights_dir() -> Path:
    return hf_hub_cache() / ("models--" + WEIGHTS_REPO.replace("/", "--")) / "snapshots" / WEIGHTS_REVISION


def supported() -> bool:
    return sys.platform == "darwin" and platform.machine() == "arm64"


def missing() -> list[str]:
    if not supported():
        return ["it runs on Apple Silicon only"]
    # The marker is written once every package is in: a half-made environment does not count.
    out = [] if (env_dir() / PORT_COMMIT).is_file() else ["its Python environment is not set up"]
    if not all((weights_dir() / name).is_file() for name in WEIGHTS):
        out.append("weights not downloaded")
    return out


def install() -> None:
    if not supported():
        raise RuntimeError("MOSS-SoundEffect runs on Apple Silicon only")
    uv = locate.find("uv", env_var="APOLLO_UV")
    if not uv:
        raise RuntimeError("install uv first")
    if not locate.find("git", env_var="APOLLO_GIT"):
        raise RuntimeError("install git first")
    env = {k: v for k, v in os.environ.items() if k not in ("VIRTUAL_ENV", "HF_HOME", "HF_HUB_OFFLINE")}
    if not (env_dir() / PORT_COMMIT).is_file():
        if not python().is_file():
            subprocess.run([uv, "venv", "--python", "3.12", str(env_dir())], env=env, check=True)
        pip = [uv, "pip", "install", "--python", str(python())]
        subprocess.run([*pip, "--no-deps", "-r", str(REQUIREMENTS)], env=env, check=True)
        subprocess.run([*pip, "--no-deps", f"git+{PORT_REPO}@{PORT_COMMIT}"], env=env, check=True)
        (env_dir() / PORT_COMMIT).write_text("installed\n", encoding="utf-8")
    if "weights not downloaded" in missing():
        code = ("from huggingface_hub import snapshot_download; "
                f"snapshot_download({WEIGHTS_REPO!r}, revision={WEIGHTS_REVISION!r})")
        subprocess.run([str(python()), "-c", code], env=env, check=True)
    if missing():
        raise RuntimeError("; ".join(missing()))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--yes", action="store_true", help="agreed to the download beforehand")
    args = ap.parse_args()
    if not missing():
        print("MOSS-SoundEffect is ready")
        return
    print(f"MOSS-SoundEffect v2.0: {'; '.join(missing())}\n"
          f"Port {PORT_REPO} at {PORT_COMMIT[:7]} (Apache-2.0) into {env_dir()}; weights {WEIGHTS_REPO} "
          f"(Apache-2.0), {WEIGHTS_GB:g} GB; about {DOWNLOAD_GB:g} GB in all.")
    if not args.yes and input("Download and install? [y/N] ").strip().lower() != "y":
        sys.exit("Nothing downloaded.")
    install()
    print("MOSS-SoundEffect is ready.")


if __name__ == "__main__":
    main()
