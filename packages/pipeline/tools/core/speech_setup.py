"""Set up speech for Apollo: its own Python environment and its models.

    python -m tools.core.speech_setup            # says what it needs, then asks
    python -m tools.core.speech_setup --yes      # agreed beforehand

Apple Silicon only (MLX). Kokoro speaks in preset voices, Chatterbox Turbo copies a voice, Whisper
writes down what is said and Demucs takes a song apart. Versions and model revisions are pinned.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import platform
import subprocess
import sys
import urllib.request
from pathlib import Path

from tools.core import locate
from tools.lib.ai_defaults import hf_hub_cache

VERSION = "1"
DOWNLOAD_GB = 4.4
REQUIREMENTS = Path(__file__).resolve().parent / "ai_scripts" / "speech" / "requirements.txt"
RELEASE = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
FILES = {  # name -> (bytes, sha256)
    "kokoro-v1.0.onnx": (325532387, "7d5df8ecf7d4b1878015a32686053fd0eebe2bc377234608764cc0ef3636a6c5"),
    "voices-v1.0.bin": (28214398, "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d"),
}
SNAPSHOTS = {
    "whisper": ("mlx-community/whisper-large-v3-turbo-asr-4bit", "321a6ead9f6e0646bc8188a54d2a470e275c6b76"),
    "chatterbox": ("mlx-community/chatterbox-turbo-fp16", "b2d0a13aa7cfff0a06d9acb247ae91c8f19a6d75"),
    "s3tokenizer": ("mlx-community/S3TokenizerV2", "e0c9886f0e1c35ae85b1f27277416fb19fc72bec"),
}
# demucs-mlx checks its own download against digests it carries.
FETCH = """
import sys
from huggingface_hub import snapshot_download
from demucs_mlx.api import Separator
for pair in sys.argv[1:]:
    repo, revision = pair.split("@")
    snapshot_download(repo, revision=revision)
Separator(model="htdemucs")
"""


def folder() -> Path:
    return Path(os.environ.get("APOLLO_SPEECH_DIR", Path.home() / "apollo" / "engines" / "speech")).expanduser()


def python() -> Path:
    return folder() / "bin" / "python"


def model_file(name: str) -> Path:
    return folder() / "models" / name


def snapshot(name: str) -> Path:
    repo, revision = SNAPSHOTS[name]
    return hf_hub_cache() / ("models--" + repo.replace("/", "--")) / "snapshots" / revision


def marker() -> Path:
    """Written once everything is in, so a half-made set-up does not count."""
    return folder() / f"apollo-speech-{VERSION}"


def supported() -> bool:
    return sys.platform == "darwin" and platform.machine() == "arm64"


def missing() -> list[str]:
    if not supported():
        return ["it runs on Apple Silicon only"]
    out = [] if marker().is_file() and python().is_file() else ["not set up"]
    if not all(snapshot(name).is_dir() for name in SNAPSHOTS):
        out.append("models not downloaded")
    return out


def _fetch(name: str) -> None:
    target = model_file(name)
    size, digest = FILES[name]
    if target.is_file() and target.stat().st_size == size:
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_suffix(".partial")
    found = hashlib.sha256()
    with urllib.request.urlopen(RELEASE + name, timeout=60) as response, partial.open("wb") as out:
        while chunk := response.read(1 << 20):
            out.write(chunk)
            found.update(chunk)
    if found.hexdigest() != digest:
        partial.unlink()
        raise RuntimeError(f"{name} is not the file that was pinned: not kept")
    partial.replace(target)


def install() -> None:
    if not supported():
        raise RuntimeError("speech runs on Apple Silicon only")
    uv = locate.find("uv", env_var="APOLLO_UV")
    if not uv:
        raise RuntimeError("install uv first")
    env = {k: v for k, v in os.environ.items() if k not in ("VIRTUAL_ENV", "HF_HUB_OFFLINE")}
    if not python().is_file():
        subprocess.run([uv, "venv", "--python", "3.12", str(folder())], env=env, check=True)
    subprocess.run([uv, "pip", "install", "--python", str(python()), "-r", str(REQUIREMENTS)], env=env, check=True)
    for name in FILES:
        _fetch(name)
    subprocess.run([str(python()), "-I", "-c", FETCH, *(f"{r}@{v}" for r, v in SNAPSHOTS.values())],
                   env=env, check=True)
    # Chatterbox asks for its tokenizer by branch: offline, that is read from this file.
    ref = snapshot("s3tokenizer").parents[1] / "refs" / "main"
    if not ref.is_file():
        ref.parent.mkdir(parents=True, exist_ok=True)
        ref.write_text(SNAPSHOTS["s3tokenizer"][1], encoding="utf-8")
    marker().write_text("installed\n", encoding="utf-8")
    print(f"ready: {folder()}", flush=True)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--yes", action="store_true", help="download without asking")
    if not ap.parse_args().yes:
        print(f"This downloads about {DOWNLOAD_GB} GB of models and packages. Run again with --yes to agree.")
        return 1
    install()
    return 0


if __name__ == "__main__":
    sys.exit(main())
