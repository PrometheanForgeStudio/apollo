"""Direct3D-V3 on the Downloads tab: the geometry, and three extras that each need an approval."""

from __future__ import annotations

import shutil
from pathlib import Path

from muse.models.direct3d import install as setup
from hephaestus import optin
from hephaestus.components.model import Component, Recipe, setup_module, used

EXTRAS = {      # name in `direct3d_setup.EXTRAS` -> (title, purpose, licence)
    "texture": ("Direct3D-V3 painting", "colour for Direct3D-V3's meshes", "MIT weights; renderer non-commercial"),
    "vecshape": ("VecShape", "Direct3D-V3's own coarse mesh, not for the EU, UK or South Korea",
                 "MIT; Tencent FlashVDM parts"),
    "qwen": ("Qwen-Image 2.1 Turbo", "the normal maps Direct3D-V3 sharpens detail from", "Qwen Research License"),
}


def rows() -> list[Component]:
    """Listed everywhere, so the warnings can be approved; installed only on NVIDIA Linux."""
    supported = setup.supported()
    folder = setup.engine_dir()
    ready = not setup.missing()
    elsewhere = "Apollo sets it up on Linux with an NVIDIA card (CUDA 13)."
    out = [Component("direct3d", "Direct3D-V3", "model", "adds detail to a mesh from its picture",
                     "MIT; DINOv3 License", setup.UPSTREAM.removesuffix(".git"), setup.DOWNLOAD_GB, ready,
                     str(folder), used(folder), ["git", "uv"], ", ".join(setup.missing()),
                     installable=supported and not ready, removable=setup.checkout().is_dir(),
                     hint="Request access to DINOv3 on Hugging Face and run `hf auth login` first." if supported
                          else elsewhere)]
    for extra, (name, purpose, licence) in EXTRAS.items():
        warning = optin.OPT_INS[setup.approval(extra)]
        agreed = optin.accepted(warning.id)
        there = ready and setup.extra_marker(extra).is_file()
        out.append(Component(
            warning.id, name, "model", purpose, licence, warning.licence_url, setup.EXTRAS[extra],
            there and bool(agreed), str(folder), None, ["direct3d"], "" if there else "not installed",
            installable=supported and bool(agreed) and not there, removable=setup.extra_marker(extra).is_file(),
            hint=elsewhere if not supported else "" if agreed else "Off. Agree to the licence before installing.",
            terms=warning.terms, agreed=agreed["country"] if agreed else ""))
    return out


def _remove(c: Component, folder: Path) -> None:
    if folder != setup.engine_dir().resolve() or not (folder / "source" / ".git").is_dir():
        raise RuntimeError(f"{folder} is not a Direct3D-V3 folder Apollo made: not removed")
    shutil.rmtree(folder)


def _remove_extra(extra: str):
    def remove(c: Component, folder: Path) -> None:
        if folder != setup.engine_dir().resolve() or not setup.extra_marker(extra).is_file():
            raise RuntimeError(f"{folder} holds no {c.name} Apollo installed: not removed")
        for part in setup.extra_folders(extra):
            shutil.rmtree(part, ignore_errors=True)
        setup.extra_marker(extra).unlink()
    return remove


# (place on the Downloads tab, what makes the row or rows)
ROWS = ((400, rows),)
RECIPES = {
    "direct3d": Recipe(setup_module("direct3d_setup"), _remove),
    **{setup.approval(extra): Recipe(setup_module("direct3d_setup", f"--{extra}"), _remove_extra(extra))
       for extra in EXTRAS},
}
