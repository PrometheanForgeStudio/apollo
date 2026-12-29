"""What outputs are made from: a version's finished model and the asset's reference picture."""

from __future__ import annotations

import shutil
from pathlib import Path

from tools.core.assets import Library
from tools.core.outputs.blender import SCRIPTS, run_script
from tools.core.storage import read_json


def model_of(library: Library, asset_id: str, version: str) -> tuple[dict, Path]:
    """The version's finished model. ValueError when it has none."""
    record = library.get_version(asset_id, version)
    art = record["artifacts"].get(record.get("main_artifact") or "")
    if not art or art.get("kind") != "mesh.glb":
        raise ValueError(f"{version} has no model")
    return record, library.version_dir(asset_id, version) / art["path"]


def reference_of(library: Library, asset_id: str) -> Path | None:
    library.get(asset_id)
    return next(iter(sorted(library.asset_dir(asset_id).glob("reference.*"))), None)


def set_reference(library: Library, asset_id: str, source: Path) -> Path:
    """Keep the picture the asset is meant to look like. A new one replaces the old."""
    suffix = source.suffix.lower()
    if suffix not in (".png", ".jpg", ".jpeg", ".webp") or not source.is_file():
        raise ValueError("give a png, jpg or webp picture")
    library.get(asset_id)
    for old in library.asset_dir(asset_id).glob("reference.*"):
        old.unlink()
    target = library.asset_dir(asset_id) / f"reference{suffix}"
    shutil.copy2(source, target)
    return target


def look_at_reference(library: Library, asset_id: str, box: list[float]) -> dict:
    """Part of the reference picture, enlarged. `box` is left, top, right, bottom, from 0 to 1."""
    reference = reference_of(library, asset_id)
    if not reference:
        raise ValueError("this asset has no reference picture")
    if len(box) != 4 or not (0 <= box[0] < box[2] <= 1 and 0 <= box[1] < box[3] <= 1):
        raise ValueError("a crop is left, top, right, bottom, each from 0 to 1, left < right and top < bottom")
    work = library.asset_dir(asset_id) / "reviews" / "reference"
    work.mkdir(parents=True, exist_ok=True)
    script = SCRIPTS / "crop_picture.py"
    run_script(script, [reference, work / "crop.png", work / "crop.json", *box], work)
    return {"report": read_json(work / "crop.json"), "image": str(work / "crop.png")}
