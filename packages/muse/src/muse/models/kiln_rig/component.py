"""The auto-rigger and text-to-motion on the Downloads tab."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from hephaestus import optin
from hephaestus.components.model import Component, Recipe
from muse.lib.ai_defaults import autorig_py
from muse.models.kiln_rig.provider import KILN, unimate_home


UNIMATE_GB = 3.2


def skintokens() -> Component:
    script = autorig_py()
    here = False
    if script.is_file():
        try:
            here = subprocess.run([sys.executable, str(script), "status", "--quick"], capture_output=True,
                                  timeout=60).returncode == 0
        except (OSError, subprocess.SubprocessError):
            pass
    return Component("skintokens", "SkinTokens auto-rig", "model", "fits a skeleton to a character",
                     "MIT code and checkpoints", "https://huggingface.co/VAST-AI/SkinTokens", 5.6, here,
                     str(Path.home() / ".cache" / "blender-kiln" / "skintokens"), None, ["git", "uv"],
                     "" if here else "not set up",
                     installable=not here)


def unimate() -> Component:
    """Listed everywhere, so its warning can be approved; its setup is a shell wrapper, so not on Windows."""
    agreed = optin.accepted("unimate")
    home = unimate_home()
    here = (home / "kiln-install.json").is_file()
    supported = sys.platform != "win32"
    return Component("unimate", "UniMate text-to-motion", "model", "motion from a description, on any rig",
                     "MIT code, CC BY-NC 4.0 weights (non-commercial)", optin.UNIMATE.licence_url, UNIMATE_GB,
                     here and bool(agreed), str(home), None, ["git", "uv", "blender"],
                     "" if here else "not set up", installable=supported and bool(agreed) and not here,
                     hint="Not set up on Windows." if not supported else
                          "" if agreed else "Off. Approve the licence before installing.",
                     terms=optin.UNIMATE.terms, agreed=agreed["country"] if agreed else "")


def _blender_env(env: dict, location_of) -> None:
    if location_of("blender"):
        env["BLENDER"] = location_of("blender")


# (place on the Downloads tab, what makes the row or rows)
ROWS = ((1000, skintokens), (1400, unimate),)
RECIPES = {
    "skintokens": Recipe(lambda c: [sys.executable, "-u", str(autorig_py()), "setup", "--yes"]),
    "unimate": Recipe(lambda c: [sys.executable, "-u", str(KILN / "unimate.py"), "setup"], env=_blender_env),
}
