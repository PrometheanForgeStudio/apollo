"""The image-to-3D models: Pixal3D and TRELLIS.2, Hunyuan3D and Stable Fast 3D."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from tools.core import hunyuan_setup
from tools.core import optin
from tools.core import pixal3d_setup as pixal
from tools.core import sf3d_setup
from tools.core.components.model import Component, Recipe, setup_module, used


def manifest_complete(folder: Path) -> bool:
    try:
        files = json.loads((folder / pixal.MANIFEST).read_text(encoding="utf-8"))["files"]
    except (OSError, ValueError, KeyError):
        return False
    return all((folder / Path(f["name"]).name).is_file() for f in files)


def engine_models() -> list[Component]:
    sets = [
        ("pixal3d", "Pixal3D", "image-to-3D from one picture; also builds the engine", pixal.models_dir(),
         pixal.DOWNLOAD_GB, "Weights MIT; DINOv3 encoder: DINOv3 License; matting MIT",
         f"https://huggingface.co/{pixal.WEIGHTS_REPO}", []),
        ("pixal3d-multiview", "Pixal3D front and back", "builds from two or four pictures", pixal.mv_models_dir(),
         pixal.MV_DOWNLOAD_GB, "MIT; DINOv3 License", f"https://huggingface.co/{pixal.MV_REPO}", ["pixal3d"]),
        ("trellis2", "TRELLIS.2", "a second image-to-3D model", pixal.trellis_models_dir(),
         pixal.TRELLIS_DOWNLOAD_GB, "MIT; DINOv3 License", f"https://huggingface.co/{pixal.MATTE_REPO}", ["pixal3d"]),
    ]
    out = []
    for cid, name, purpose, folder, size, licence, source, needs in sets:
        complete = (all((folder / n).is_file() for n in pixal.TRELLIS_FILES) if cid == "trellis2"
                    else manifest_complete(folder))
        built = pixal.cli_path().is_file()
        out.append(Component(cid, name, "model", purpose, licence, source, size, complete and built, str(folder),
                             used(folder), needs, "" if complete and built else
                             ("the engine is not built" if complete else "weights not downloaded"),
                             installable=True, removable=folder.is_dir()))
    return out


def hunyuan() -> Component:
    agreed = optin.accepted("hunyuan3d")
    left = hunyuan_setup.missing()
    folder = hunyuan_setup.engine_dir()
    return Component("hunyuan3d", "Hunyuan3D 2.0", "model", "another image-to-3D model, not for the EU, UK or South Korea",
                     "Tencent Hunyuan Community License", optin.HUNYUAN3D.licence_url, hunyuan_setup.download_gb(),
                     not left and bool(agreed), str(folder), used(folder), ["python-packages"],
                     ", ".join(left), installable=bool(agreed) and bool(left), removable=folder.is_dir(),
                     hint="" if agreed else "Off. Agree to the licence before installing.",
                     terms=optin.HUNYUAN3D.terms, agreed=agreed["country"] if agreed else "")


def sf3d() -> Component:
    """Listed everywhere, so its warning can be approved; installed only where Apollo can set it up."""
    supported = sf3d_setup.platform_name() is not None
    agreed = optin.accepted("sf3d")
    left = sf3d_setup.missing()
    folder = sf3d_setup.engine_dir()
    return Component("sf3d", "Stable Fast 3D", "model", "a quicker, rougher image-to-3D model",
                     "Stability AI Community License", optin.SF3D.licence_url, sf3d_setup.DOWNLOAD_GB,
                     not left and bool(agreed), str(folder), used(folder), ["git", "uv"], ", ".join(left),
                     installable=supported and bool(agreed) and bool(left), removable=sf3d_setup.ready_marker().is_file(),
                     hint="Apollo sets it up on Apple Silicon and on Linux with an AMD card." if not supported else
                          "The weights are in the Hugging Face cache, which other programs share: remove them there."
                          if agreed else "Off. Agree to the licence before installing.",
                     terms=optin.SF3D.terms, agreed=agreed["country"] if agreed else "")


def _remove_set(c: Component, folder: Path) -> None:
    if folder.parent != (pixal.engine_dir() / "models").resolve():
        raise RuntimeError(f"{folder} is outside Apollo's model folder: not removed")
    shutil.rmtree(folder)


def _remove_hunyuan(c: Component, folder: Path) -> None:
    if folder != hunyuan_setup.engine_dir().resolve() or not (folder / "source" / ".git").is_dir():
        raise RuntimeError(f"{folder} is not a Hunyuan3D folder Apollo made: not removed")
    shutil.rmtree(folder)


def _remove_sf3d(c: Component, folder: Path) -> None:
    if folder != sf3d_setup.engine_dir().resolve() or not sf3d_setup.ready_marker().is_file():
        raise RuntimeError(f"{folder} is not a Stable Fast 3D folder Apollo made: not removed")
    shutil.rmtree(folder)


RECIPES = {
    "pixal3d": Recipe(setup_module("pixal3d_setup"), _remove_set),
    "pixal3d-multiview": Recipe(setup_module("pixal3d_setup", "--multiview"), _remove_set),
    "trellis2": Recipe(setup_module("pixal3d_setup", "--trellis"), _remove_set),
    "hunyuan3d": Recipe(setup_module("hunyuan_setup"), _remove_hunyuan),
    "sf3d": Recipe(setup_module("sf3d_setup"), _remove_sf3d),
}
