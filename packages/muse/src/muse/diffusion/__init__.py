"""The model files the loading and sampling nodes read: where they are, what each one is, and its
licence. Stdlib only; the code that runs a model is in `runtime/`, in the worker.

Checkpoints are `.safetensors` files in `~/apollo/models/checkpoints` (or `APOLLO_CHECKPOINTS`); a
link to a file elsewhere will do. A pickled `.ckpt` can run code when loaded, so none is listed.
A file beside a checkpoint, `<name>.licence.json`, says what its licence is; without one it is
`unknown`.
"""

from __future__ import annotations

import json
import os
import struct
from pathlib import Path

from muse.models.realesrgan import install as realesrgan_setup
from hephaestus.licensing import LicenceRecord
from muse.lib.ai_defaults import hf_hub_cache


RUNTIME = Path(__file__).resolve().parent / "runtime"
# The one architecture so far. These are its settings and tokenizer, not its weights.
CONFIG_REPO = "stable-diffusion-v1-5/stable-diffusion-v1-5"
CONFIG_REVISION = "451f4fe16113bff5a5d2269ed5ad43b0592e9a14"
CONFIG_FILES = ["model_index.json", "scheduler/*.json", "text_encoder/config.json", "tokenizer/*",
                "unet/config.json", "vae/config.json"]
# Licences that Apollo only runs after a person approves; there is no approval for a checkpoint yet.
BLOCKED = ("non-commercial", "territory-restricted")
_HEADER_LIMIT = 20_000_000


def folder() -> Path:
    override = os.environ.get("APOLLO_CHECKPOINTS")
    return Path(override).expanduser() if override else Path.home() / "apollo" / "models" / "checkpoints"


def lora_folder() -> Path:
    override = os.environ.get("APOLLO_LORAS")
    return Path(override).expanduser() if override else folder().parent / "loras"


def controlnet_folder() -> Path:
    override = os.environ.get("APOLLO_CONTROLNETS")
    return Path(override).expanduser() if override else folder().parent / "controlnet"


def _listed(found: Path) -> tuple[str, ...]:
    return tuple(sorted(p.relative_to(found).as_posix() for p in found.rglob("*.safetensors") if p.is_file())) \
        if found.is_dir() else ()


def checkpoints() -> tuple[str, ...]:
    return _listed(folder())


def loras() -> tuple[str, ...]:
    return _listed(lora_folder())


def controlnets() -> tuple[str, ...]:
    return _listed(controlnet_folder())


def config_folder() -> Path | None:
    found = hf_hub_cache() / ("models--" + CONFIG_REPO.replace("/", "--")) / "snapshots" / CONFIG_REVISION
    return found if (found / "unet" / "config.json").is_file() else None


def _tensors(path: Path) -> dict:
    """The header of a safetensors file: its tensors and their shapes. No tensor is read."""
    try:
        with path.open("rb") as handle:
            (size,) = struct.unpack("<Q", handle.read(8))
            if size > _HEADER_LIMIT:
                raise ValueError("its header is too long")
            header = json.loads(handle.read(size))
        if not isinstance(header, dict):
            raise ValueError("its header is not an object")
    except (OSError, ValueError, struct.error) as e:
        raise ValueError(f"{path.name} is not a safetensors file: {e}") from None
    return header


def _check_architecture(path: Path) -> None:
    """Stable Diffusion 1.x: a four-channel U-Net that reads 768-wide text."""
    header = _tensors(path)
    try:
        text = header["model.diffusion_model.input_blocks.1.1.transformer_blocks.0.attn2.to_k.weight"]["shape"][1]
        channels = header["model.diffusion_model.input_blocks.0.0.weight"]["shape"][1]
    except (KeyError, IndexError, TypeError):
        text = channels = None
    if (text, channels) != (768, 4):
        raise ValueError(f"{path.name} is not a Stable Diffusion 1.x checkpoint, the only kind these nodes run")


def licence(path: Path, what: str = "Checkpoint") -> LicenceRecord:
    """What the file beside a model says. Nothing said, or said badly, is `unknown`."""
    name = f"{what} {path.name}"
    try:
        said = json.loads(path.with_suffix(".licence.json").read_text(encoding="utf-8"))
        return LicenceRecord(name, str(said["licence"]), weights_licence=said.get("weights_licence"),
                             source_url=said.get("source_url"), verified_on=said.get("verified_on"),
                             notes=said.get("licence_note"))
    except (OSError, KeyError, ValueError, TypeError, AttributeError):
        return LicenceRecord(name, "unknown")


def _identity(path: Path) -> str:
    """Size and time go with the stage, so that a replaced file is not taken for the cached one."""
    stat = path.stat()
    return f"{stat.st_size}-{stat.st_mtime_ns}"


def _allowed(name: str, record: LicenceRecord) -> dict:
    if record.classification in BLOCKED:
        raise ValueError(f"{name} is {record.classification}; Apollo does not run such a model in a workflow yet")
    return record.to_dict()


def checkpoint(name: str) -> dict:
    """What a run needs of this checkpoint. Raises ValueError, saying what is wrong."""
    if name not in checkpoints():
        raise ValueError(f"no checkpoint {name!r} in {folder()}; put a .safetensors file there")
    path = folder() / name
    _check_architecture(path)
    said = _allowed(name, licence(path))
    config = config_folder()
    if config is None:
        raise ValueError("install the Stable Diffusion 1.5 settings in Models & tools > Downloads")
    return {"file": str(path), "config": str(config), "identity": _identity(path), "licence": said}


def upscalers() -> dict[str, Path]:
    """Real-ESRGAN weights: the ones Apollo downloads, and those in `models/upscale_models`."""
    found = {}
    for place in (folder().parent / "upscale_models", realesrgan_setup.folder()):
        for path in sorted(place.glob("*")) if place.is_dir() else []:
            if path.suffix in (".pth", ".safetensors") and path.is_file():
                found[path.name] = path
    return found


def upscaler(name: str) -> dict:
    """What a run needs of this upscale model."""
    path = upscalers().get(name)
    if path is None:
        raise ValueError(f"no upscale model {name!r}; install Real-ESRGAN in Models & tools > Downloads")
    if path == realesrgan_setup.weights() and realesrgan_setup.installed():
        record = LicenceRecord(f"Upscale model {name}", "commercial-clear", weights_licence="BSD-3-Clause",
                               source_url="https://github.com/xinntao/Real-ESRGAN", verified_on="2026-12-30")
    else:
        record = licence(path, "Upscale model")
    return {"file": str(path), "identity": _identity(path), "licence": _allowed(name, record)}


def _own_file(name: str, names: tuple[str, ...], place: Path, what: str) -> dict:
    """A model file of the person's, or one Apollo downloaded: its path, identity and licence."""
    if name not in names:
        raise ValueError(f"no {what} {name!r} in {place}; put a .safetensors file there")
    path = place / name
    _tensors(path)
    return {"file": str(path), "identity": _identity(path), "licence": _allowed(name, licence(path, what))}


def lora(name: str) -> dict:
    return _own_file(name, loras(), lora_folder(), "LoRA")


def controlnet(name: str) -> dict:
    return _own_file(name, controlnets(), controlnet_folder(), "ControlNet")
