"""Which version of an asset has a package, and what the game has."""

from __future__ import annotations

from pathlib import Path

from tools.core import publish


def publish_to(lib) -> str | None:
    """Where publishing puts files, or None when the library isn't in a project folder."""
    folder = publish.project_folder(lib.root)
    try:
        return publish.assets_dir(folder) if folder else None
    except publish.PublishError:
        return None


def publishing(lib, asset_id: str) -> dict:
    """The version that can be published, and the one the game has."""
    if not publish.project_folder(lib.root):
        return {}
    return {"packaged": exported(lib, asset_id, None)[0], "published": publish.published(lib.root, asset_id)}


NOT_EXPORTED = "No exported version found: run the pipeline to the package stage first"


def exported(lib, asset_id: str, wanted: str | None) -> tuple[str | None, Path | None]:
    """The newest (or the wanted) version that has a package, and its export folder."""
    asset = lib.get(asset_id)
    exports = lib.asset_dir(asset_id) / "exports"
    for ver in [wanted] if wanted else list(reversed(asset["versions"])):
        # A run may have named another engine than the asset's: look under each.
        preferred = exports / asset.get("engine", "godot") / ver
        found = [preferred] if preferred.is_dir() else sorted(exports.glob(f"*/{ver}"))
        if found:
            return ver, found[0]
    return None, None
