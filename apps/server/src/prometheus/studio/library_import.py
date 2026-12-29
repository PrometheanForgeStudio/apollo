"""Copying another library's assets into a project."""

import json
import os
import shutil
from pathlib import Path

from prometheus.studio.projects import Project, ProjectError, existing_folder


def _is_asset(folder: Path) -> bool:
    try:
        record = json.loads((folder / "asset.json").read_text("utf-8"))
        return str(record["schema"]).startswith("apollo.asset/")
    except (OSError, ValueError, KeyError, TypeError):
        return False


def _find_assets(origin: Path, library: Path) -> list[Path]:
    """Every asset folder in `origin`. Hidden folders and the project's own library are left out,
    a linked folder is taken only if it is an asset itself, and an asset is not searched inside."""
    if _is_asset(origin):
        return [origin]
    found = []
    for root, folders, _ in os.walk(origin):
        deeper = []
        for name in sorted(folders):
            folder = Path(root) / name
            if name.startswith(".") or folder == library:
                continue
            if _is_asset(folder):
                found.append(folder)
            else:
                deeper.append(name)
        folders[:] = deeper  # os.walk does not follow links
    return sorted(found)


def import_assets(project: Project, source: str) -> dict:
    """Copy the assets in a folder, at any depth, into the project. The originals stay put."""
    origin = existing_folder(source)
    if not project.folder:
        raise ProjectError("Open a folder first")
    copied, skipped = [], []
    for asset in _find_assets(origin, project.library.resolve()):
        target = project.library / asset.name
        if target.exists():
            skipped.append(asset.name)
            continue
        # Copied aside first: a half-copied asset must never show up in the library.
        partial = project.library / f".{asset.name}.part"
        shutil.rmtree(partial, ignore_errors=True)
        try:
            shutil.copytree(asset, partial)
            partial.rename(target)
        except OSError as exc:
            shutil.rmtree(partial, ignore_errors=True)
            raise ProjectError(f"Couldn't copy {asset.name}: {exc}") from exc
        copied.append(asset.name)
    if not copied and not skipped:
        raise ProjectError(f"No assets in {origin}")
    return {"copied": copied, "skipped": skipped}
