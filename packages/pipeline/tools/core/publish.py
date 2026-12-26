"""Publish a package: put it into the game, when the library belongs to a project folder (ADR 0008).

    <project>/apollo/assets/       the library: every version
    <project>/<assets_dir>/<type>/<name>/   what the game uses: the package published last
    <project>/apollo/published.json  what Apollo wrote there, so it only ever replaces its own files
"""

from __future__ import annotations

import shutil
from pathlib import Path, PurePosixPath

from tools.core.storage import FileLock, read_json, sha256, slug, write_json

PROJECT_SCHEMA = "apollo.project/1"
TYPE_FOLDERS = {"prop": "props", "environment": "environment", "character": "characters",
                "sprite": "sprites", "texture": "textures", "ui": "ui", "audio": "audio",
                "music": "music", "vfx": "vfx", "other": "other"}


class PublishError(RuntimeError):
    pass


def project_folder(library: Path) -> Path | None:
    """The project folder a library belongs to, or None (the shared library, older entries)."""
    home = library.parent
    if library.name != "assets" or home.name != "apollo":
        return None
    try:
        marker = read_json(home / "project.json")
    except (OSError, ValueError):
        return None
    return home.parent if marker.get("schema") == PROJECT_SCHEMA else None


def default_assets_dir(folder: Path) -> str:
    """Where a game of this kind keeps what it loads."""
    if (folder / "Assets").is_dir() and (folder / "ProjectSettings").is_dir():
        return "Assets/Apollo"  # Unity
    if any(folder.glob("*.uproject")):
        return "ApolloImports"  # Unreal reads Content/ only as its own format: import from here
    return "assets"


def assets_dir(folder: Path) -> str:
    """The chosen folder for finished assets, relative to the project."""
    value = read_json(folder / "apollo" / "project.json").get("assets_dir")
    return check_assets_dir(folder, value) if value else default_assets_dir(folder)


def check_assets_dir(folder: Path, value: str) -> str:
    path = PurePosixPath(value.strip().replace("\\", "/"))
    target = (folder / path).resolve()
    root = folder.resolve()
    if path.is_absolute() or ".." in path.parts or not target.is_relative_to(root) or target == root:
        raise PublishError("Choose a folder inside the project, such as assets")
    if target.is_relative_to(root / "apollo"):
        raise PublishError("apollo/ is hidden from the game: choose another folder")
    return path.as_posix()


def _for_the_game(file: Path) -> bool:
    """The reports stay in the library. LICENSES.md goes along: it has to travel with the files."""
    return file.name not in ("validation.json", "engine-validation.json") and not file.name.endswith(".asset-manifest.json")


def _package(library: Path, asset: dict, version: str) -> Path | None:
    exports = library / asset["id"] / "exports"
    preferred = exports / asset.get("engine", "godot") / version
    found = [preferred] if preferred.is_dir() else sorted(exports.glob(f"*/{version}"))
    return next((p for d in found for p in sorted(d.iterdir()) if p.is_dir()), None)


def published(library: Path, asset_id: str) -> dict | None:
    """Which version of an asset the game has, and where. None if it was never published."""
    folder = project_folder(library)
    record_file = library.parent / "published.json"
    if not folder or not record_file.exists():
        return None
    mine = {path: f for path, f in read_json(record_file).items() if f["asset"] == asset_id}
    if not mine:
        return None
    first = next(iter(mine.values()))
    return {"version": first["version"], "files": sorted(mine),
            "missing": sorted(path for path in mine if not (folder / path).is_file())}


def _drop_empty(folder: Path, root: Path) -> None:
    """Folders a moved asset leaves behind, as long as nothing else is in them."""
    while folder.resolve() != root and folder.is_dir() and not any(folder.iterdir()):
        folder.rmdir()
        folder = folder.parent


def publish(library: Path, asset: dict, version: str) -> dict | None:
    """Copy `version`'s package into the game. None when there is nowhere or nothing to publish.

    All or nothing: a file Apollo didn't write, or that was changed since, stops the whole copy.
    Publishing an earlier version puts that one back.
    """
    folder = project_folder(library)
    package = folder and _package(library, asset, version)
    if not package:
        return None
    with FileLock(library.parent / "published.lock"):
        record_file = library.parent / "published.json"
        record = read_json(record_file) if record_file.exists() else {}
        mine = {path: f for path, f in record.items() if f["asset"] == asset["id"]}
        base = f"{assets_dir(folder)}/{TYPE_FOLDERS.get(asset.get('category'), 'other')}"
        name = slug(asset["name"])
        taken = folder / base / name
        owned = any(path.startswith(f"{base}/{name}/") for path in mine)
        # Another asset, or a folder of the game's own, has the name: keep apart from it.
        if taken.exists() and not owned:
            name = asset["id"]
        sources = {f"{base}/{name}/{s.relative_to(package).as_posix()}": s
                   for s in sorted(package.rglob("*")) if s.is_file() and _for_the_game(s)}
        root = folder.resolve()
        changed = []
        for path in sources:
            target = folder / path
            if not target.resolve().is_relative_to(root):
                raise PublishError(f"{path} leads out of the project")
            if target.exists() and (path not in mine or sha256(target) != mine[path]["sha256"]):
                changed.append(path)
        if changed:
            raise PublishError("Not published, because these files were changed or aren't "
                               "Apollo's: " + ", ".join(changed))
        for path, source in sources.items():
            (folder / path).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, folder / path)
        # An earlier version's files that this one doesn't have, unless someone changed them.
        for path, entry in mine.items():
            if path in sources:
                continue
            old = folder / path
            if old.is_file() and sha256(old) == entry["sha256"]:
                old.unlink()
                _drop_empty(old.parent, root)
            del record[path]
        for path, source in sources.items():
            record[path] = {"asset": asset["id"], "version": version, "sha256": sha256(source)}
        write_json(record_file, record)
    return {"version": version, "folder": str(folder / base / name), "files": list(sources)}
