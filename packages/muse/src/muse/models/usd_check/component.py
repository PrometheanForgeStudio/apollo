"""usd-check on the Downloads tab."""

from __future__ import annotations


from hephaestus.components.model import Component, Recipe, setup_module, used
from muse.models.usd_check import install as usd_check_setup


def usdz_checker() -> Component:
    here = usd_check_setup.installed()
    return Component("usd-check", "USDZ checker (usd-core)", "tool",
                     "checks a USDZ export against Apple's AR Quick Look rules", "TOST-1.0",
                     "https://pypi.org/project/usd-core/", usd_check_setup.SIZE_GB, here, str(usd_check_setup.folder()),
                     used(usd_check_setup.folder()) if here else None, ["uv"], "" if here else "not downloaded",
                     installable=not here, removable=here)


# (place on the Downloads tab, what makes the row or rows)
ROWS = ((1220, usdz_checker),)
RECIPES = {"usd-check": Recipe(setup_module("usd_check_setup"), lambda c, folder: usd_check_setup.remove())}
