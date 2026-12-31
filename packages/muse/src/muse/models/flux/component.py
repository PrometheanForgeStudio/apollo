"""FLUX.2 klein on the Downloads tab: the MLX weights, and the stable-diffusion.cpp set."""

from __future__ import annotations

import sys
from pathlib import Path

from hephaestus.components.model import Component, Recipe, setup_module, used
from muse.components import hub
from muse.models.flux import install as sdcpp_setup


FLUX = ("black-forest-labs/FLUX.2-klein-4B", "e7b7dc27f91deacad38e78976d1f2b499d76a294",
        ["tokenizer/*", "transformer/*", "text_encoder/*", "vae/*"])


def klein() -> Component:
    repo, revision, _ = FLUX
    return hub.row("flux2-klein", "FLUX.2 klein 4B", "draws concept, back and skin pictures", repo, revision, 15.0,
                   "Apache-2.0", "transformer/diffusion_pytorch_model.safetensors")


def _remove_sdcpp(c: Component, folder: Path) -> None:
    if folder != sdcpp_setup.folder().resolve():
        raise RuntimeError(f"{folder} is not the folder Apollo made: not removed")
    sdcpp_setup.remove_weights()             # the weights; the small engine stays


def sdcpp() -> list[Component]:
    """FLUX.2 Klein without MLX: offered where MFLUX does not run, and shown once installed."""
    here = sdcpp_setup.installed()
    if sys.platform == "darwin" and not here:
        return []
    return [Component("flux2-sdcpp", "FLUX.2 klein 4B (stable-diffusion.cpp)", "model",
                      "draws concept, back and skin pictures without MLX", "MIT engine, Apache-2.0 weights",
                      "https://github.com/leejet/stable-diffusion.cpp", sdcpp_setup.download_gb(), here,
                      str(sdcpp_setup.folder()), used(sdcpp_setup.folder()), [], "" if here else "not downloaded",
                      installable=not here and sdcpp_setup.build() is not None,
                      removable=sdcpp_setup.weights() is not None,
                      hint="" if here or sdcpp_setup.build() else "No release build for this machine.")]


# (place on the Downloads tab, what makes the row or rows)
ROWS = ((500, klein), (700, sdcpp),)
RECIPES = {
    "flux2-klein": hub.download(*FLUX),
    "flux2-sdcpp": Recipe(setup_module("sdcpp_setup"), _remove_sdcpp),
}
