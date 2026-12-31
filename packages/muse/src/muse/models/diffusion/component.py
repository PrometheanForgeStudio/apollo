"""What the loading and sampling nodes use, on the Downloads tab."""

from __future__ import annotations


from hephaestus.components.model import Component, Recipe, setup_module
from muse.components import hub
from muse import diffusion
from muse.models.diffusion import install as diffusion_setup


SD15 = (diffusion.CONFIG_REPO, diffusion.CONFIG_REVISION, diffusion.CONFIG_FILES)


def settings() -> Component:
    repo, revision, _ = SD15
    return hub.row("sd15-settings", "Stable Diffusion 1.5 settings",
                   "what the loading and sampling nodes read a checkpoint with (bring your own .safetensors)", repo, revision,
                   0.002, "CreativeML OpenRAIL-M", "unet/config.json")


def add_ons() -> list[Component]:
    """LoRAs and ControlNets for the loading and sampling nodes."""
    out = []
    for cid, model in diffusion_setup.MODELS.items():
        here = model.installed()
        out.append(Component(cid, model.name, "model", model.purpose, model.licence, model.source,
                             round(model.size / 1e9, 2), here, str(model.path.parent),
                             round(model.size / 1e9, 2) if here else None, ["python-packages"],
                             "" if here else "not downloaded", installable=not here, removable=here))
    return out


def _add_on(cid: str) -> Recipe:
    return Recipe(setup_module("diffusion_setup", "--model", cid),
                  lambda c, folder: diffusion_setup.remove(diffusion_setup.MODELS[cid]))


# (place on the Downloads tab, what makes the row or rows)
ROWS = ((550, settings), (600, add_ons),)
RECIPES = {
    "sd15-settings": hub.download(*SD15),
    **{component_id: _add_on(component_id) for component_id in diffusion_setup.MODELS},
}
