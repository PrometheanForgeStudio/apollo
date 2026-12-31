"""Fetch a LoRA or ControlNet for the loading and sampling nodes, with its licence record.

The files arrive only after a yes, from a pinned revision, and are kept only if their checksum fits.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from tools.core import diffusion


@dataclass(frozen=True)
class Model:
    name: str
    purpose: str
    repo: str
    revision: str
    file: str
    saved_as: str
    kind: str  # "lora" | "controlnet"
    size: int
    sha256: str
    licence: str

    @property
    def path(self) -> Path:
        return (diffusion.lora_folder() if self.kind == "lora" else diffusion.controlnet_folder()) / self.saved_as

    @property
    def source(self) -> str:
        return f"https://huggingface.co/{self.repo}"

    def installed(self) -> bool:
        return self.path.is_file() and self.path.stat().st_size == self.size


MODELS = {
    "lcm-lora-sd15": Model(
        "LCM LoRA (SD 1.5)", "draws a picture in about 4 steps with the lcm sampler",
        "latent-consistency/lcm-lora-sdv1-5", "cf2fced511dbe7e26c8d1d397e728fbab875db4b",
        "pytorch_lora_weights.safetensors", "lcm-lora-sdv1-5.safetensors", "lora", 134_621_556,
        "8f90d840e075ff588a58e22c6586e2ae9a6f7922996ee6649a7f01072333afe4", "CreativeML OpenRAIL++-M"),
    "controlnet-scribble-sd15": Model(
        "Scribble ControlNet (SD 1.5)", "lets a rough drawing steer the picture",
        "lllyasviel/control_v11p_sd15_scribble", "3564ec7b87dd706d5fc760d21c9e90bb160d1e9f",
        "diffusion_pytorch_model.fp16.safetensors", "control_v11p_sd15_scribble.fp16.safetensors", "controlnet",
        722_598_642, "46be9cc44d61ed0a0bed0b34746541c1b274e7194f2262dca7671048562bdfa1", "CreativeML OpenRAIL-M"),
    "panorama-lora-sd15": Model(
        "360 panorama LoRA (SD 1.5)", "draws an all-round sky or room from a prompt starting with qxj",
        "ProGamerGov/360-Diffusion-LoRA-sd-v1-5", "7e572bfa4b8590327ce6afca2dd41fa054ee7025",
        "360Diffusion_v1.safetensors", "360-diffusion-v1-sd15.safetensors", "lora", 151_110_750,
        "9b92dc96337b21aff22e7d7a516f4c8ad7b637d9c5d0715c1655fc61398e00c9", "CreativeML OpenRAIL-M"),
}


def download(model: Model) -> None:
    model.path.parent.mkdir(parents=True, exist_ok=True)
    part = model.path.with_suffix(".part")
    url = f"{model.source}/resolve/{model.revision}/{model.file}"
    print(f"downloading {url}", flush=True)
    with urllib.request.urlopen(url, timeout=60) as response, open(part, "wb") as out:
        digest = hashlib.sha256()
        while block := response.read(1 << 20):
            digest.update(block)
            out.write(block)
    if digest.hexdigest() != model.sha256:
        part.unlink()
        raise RuntimeError("the download does not match its expected checksum: not kept")
    part.replace(model.path)
    said = {"licence": "conditional", "weights_licence": model.licence, "source_url": model.source,
            "licence_note": "commercial use allowed, with the licence's use restrictions"}
    model.path.with_suffix(".licence.json").write_text(json.dumps(said, indent=2), encoding="utf-8")
    print(f"ready: {model.path}", flush=True)


def remove(model: Model) -> None:
    """Only the file Apollo downloaded and its licence record, never their folder."""
    model.path.unlink(missing_ok=True)
    model.path.with_suffix(".licence.json").unlink(missing_ok=True)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--model", required=True, choices=MODELS)
    ap.add_argument("--yes", action="store_true", help="download without asking")
    args = ap.parse_args()
    model = MODELS[args.model]
    if not args.yes:
        print(f"This downloads {model.size // 1_000_000} MB ({model.licence}). Run again with --yes to agree.")
        return 1
    if not model.installed():
        download(model)
    return 0


if __name__ == "__main__":
    sys.exit(main())
