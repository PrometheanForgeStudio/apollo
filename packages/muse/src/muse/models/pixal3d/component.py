"""Pixal3D, its multiview set and TRELLIS.2 on the Downloads tab."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from hephaestus.components.model import Component, Recipe, setup_module, used
from muse.models.pixal3d import install as pixal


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


def _remove_set(c: Component, folder: Path) -> None:
    if folder.parent != (pixal.engine_dir() / "models").resolve():
        raise RuntimeError(f"{folder} is outside Apollo's model folder: not removed")
    shutil.rmtree(folder)


# (place on the Downloads tab, what makes the row or rows)
ROWS = ((100, engine_models),)
RECIPES = {
    "pixal3d": Recipe(setup_module("pixal3d_setup"), _remove_set),
    "pixal3d-multiview": Recipe(setup_module("pixal3d_setup", "--multiview"), _remove_set),
    "trellis2": Recipe(setup_module("pixal3d_setup", "--trellis"), _remove_set),
}
