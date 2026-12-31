"""Download the models that move a mouth to speech (about 3.9 GB).

    python -m tools.core.lipsync_setup            # says what it needs, then asks
    python -m tools.core.lipsync_setup --yes      # agreed beforehand

MuseTalk 1.5 (TMElyralab, MIT) with the Stable Diffusion VAE (MIT) and Whisper tiny (Apache-2.0).
None of MuseTalk's own code or set-up script is run: Apollo loads the weights with diffusers and
transformers in the AI environment, and finds faces with the face models. Files are pinned.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from muse.models.faces import install as faces_setup
from hephaestus import fetch
from hephaestus.components.python_env import ai_python

DOWNLOAD_GB = 3.9
MUSE = "https://huggingface.co/TMElyralab/MuseTalk/resolve/b32b9e5e6dcb70f4c9206ca35d094a6e9eec5975/musetalkV15/"
VAE = "https://huggingface.co/stabilityai/sd-vae-ft-mse/resolve/31f26fdeee1355a5c34592e401dd41e45d25a493/"
WHISPER = "https://huggingface.co/openai/whisper-tiny/resolve/169d4a4341b33bc18d8881c4b69c2e104e1cc0af/"
FILES = {  # path -> (address, bytes, sha256; the small settings files are pinned by revision and size)
    "musetalk/unet.pth": (MUSE + "unet.pth", 3400074924,
                          "7ebf6c98c181e20838e4c0054e96e944ac60d5d692cc01db42839fe11b787007"),
    "musetalk/musetalk.json": (MUSE + "musetalk.json", 748, None),
    "vae/diffusion_pytorch_model.safetensors": (VAE + "diffusion_pytorch_model.safetensors", 334643276,
                                                "a1d993488569e928462932c8c38a0760b874d166399b14414135bd9c42df5815"),
    "vae/config.json": (VAE + "config.json", 547, None),
    "whisper/model.safetensors": (WHISPER + "model.safetensors", 151061672,
                                  "7ebd0e69e78190ffe1438491fa05cc1f5c1aa3a4c4db3bc1723adbb551ea2395"),
    "whisper/config.json": (WHISPER + "config.json", 1983, None),
    "whisper/preprocessor_config.json": (WHISPER + "preprocessor_config.json", 184990, None),
}


def folder() -> Path:
    return Path(os.environ.get("APOLLO_LIPSYNC_DIR", Path.home() / "apollo" / "models" / "lipsync")).expanduser()


def missing() -> list[str]:
    out = [] if ai_python() else ["the AI Python environment is not set up"]
    out += ["the face models are not installed"] if faces_setup.missing() else []
    if not all((folder() / name).is_file() for name in FILES):
        out.append("weights not downloaded")
    return out


def install() -> None:
    for name, (address, size, digest) in FILES.items():
        fetch.pinned(address, size, digest, folder() / name)
    print(f"ready: {folder()}", flush=True)


def remove() -> None:
    for name in FILES:
        (folder() / name).unlink(missing_ok=True)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--yes", action="store_true", help="download without asking")
    if not ap.parse_args().yes:
        print(f"This downloads about {DOWNLOAD_GB} GB of models. Run again with --yes to agree.")
        return 1
    install()
    return 0


if __name__ == "__main__":
    sys.exit(main())
