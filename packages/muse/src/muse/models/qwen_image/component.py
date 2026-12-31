"""Qwen-Image on the Downloads tab."""

from __future__ import annotations


from hephaestus import optin
from hephaestus.components.model import Component, Recipe, setup_module, used
from muse.models.flux import install as sdcpp_setup


def qwen() -> Component:
    agreed = optin.accepted("qwen-image")
    here = sdcpp_setup.installed("qwen")
    have = all(sdcpp_setup.path_of(f[3]).is_file() for f in sdcpp_setup.QWEN)
    return Component("qwen-image", "Qwen-Image 2.1", "model", "a second picture model, on stable-diffusion.cpp",
                     "Qwen Research License", optin.QWEN_IMAGE.licence_url, sdcpp_setup.download_gb(model="qwen"),
                     here and bool(agreed), str(sdcpp_setup.folder()), used(sdcpp_setup.folder() / "models"), [],
                     "" if here else "not downloaded",
                     installable=bool(agreed) and not here and sdcpp_setup.build() is not None, removable=have,
                     hint="" if agreed else "Off. Approve the licence before installing.",
                     terms=optin.QWEN_IMAGE.terms, agreed=agreed["country"] if agreed else "")


# (place on the Downloads tab, what makes the row or rows)
ROWS = ((710, qwen),)
RECIPES = {"qwen-image": Recipe(setup_module("sdcpp_setup", "--qwen"), lambda c, folder: sdcpp_setup.remove_weights("qwen"))}
