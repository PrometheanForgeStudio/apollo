"""The server's one copy of what the engine's library files look like. The engine owns the format
(`tools.core.assets`); `tests/test_library_format.py` fails when this drifts from it.

The server does not import the engine: it runs it as a separate process."""

import json
from pathlib import Path

from hephaestus_server.host import host

ASSET_FILE = "asset.json"
VERSION_FILE = "version.json"
MODEL_FILES = (".glb", ".gltf", ".fbx", ".obj", ".stl", ".blend", ".usdz")


def _record(path: Path) -> dict | None:
    try:
        record = json.loads(path.read_text("utf-8"))
    except (OSError, ValueError):
        return None
    return record if isinstance(record, dict) else None


def asset_record(folder: Path) -> dict | None:
    """What an asset folder says about itself. None when it is not one, or cannot be read."""
    return _record(folder / ASSET_FILE)


def is_asset(folder: Path) -> bool:
    record = asset_record(folder)
    return bool(record) and str(record.get("schema") or "").startswith(host().asset_schema_prefix)


def has_asset(folder: Path) -> bool:
    return (folder / ASSET_FILE).is_file()


def version_records(library: Path) -> list[dict]:
    """Every version of every asset that can be read."""
    found = (_record(path) for path in library.glob(f"*/*/{VERSION_FILE}"))
    return [record for record in found if record is not None]
