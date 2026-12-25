"""A Roblox-ready copy of a packaged version: model sized in studs, PNG maps, checks, how to import.

The conversion needs numpy and Pillow, so it runs as a worker in the AI venv (`ai_scripts/roblox`).
It reads the package the approval gate let through and never changes the library.
"""

from __future__ import annotations

import json
import shutil
import tempfile
from pathlib import Path

from tools.core import procs
from tools.lib.ai_defaults import mlx_venv_python

SCRIPT = Path(__file__).resolve().parent / "ai_scripts" / "roblox" / "run.py"
KINDS = ("prop", "character", "accessory")
TIMEOUT_S = 600


class RobloxError(RuntimeError):
    pass


def _meshes(package: Path) -> dict[str, Path]:
    """The models in a package to convert, by the name of the folder each gets ("" = the only one)."""
    manifest = next(package.glob("*.asset-manifest.json"), None)
    if manifest is None:
        raise RobloxError(f"No asset manifest in {package}")
    files = json.loads(manifest.read_text(encoding="utf-8"))["files"]
    if "mesh" in files:   # LODs stay behind: Roblox makes its own
        return {"": package / files["mesh"]}
    # A prop sheet: one folder per prop, at full detail.
    return {key: package / name for key, name in sorted(files.items())
            if key.startswith("prop_") and "_lod" not in key}


def export_package(package: Path, dest: Path, *, kind: str | None = None, height_studs: float | None = None,
                   longest_studs: float | None = None) -> dict:
    """Write `dest` (which must not exist) from a package folder; returns each model's check report."""
    if dest.exists():
        raise RobloxError(f"{dest} already exists: not overwritten (remove it or choose another folder)")
    meshes = _meshes(package)
    if not meshes:
        raise RobloxError(f"No model in {package}")
    options = [f"--kind={kind}"] if kind else []
    if height_studs is not None:
        options.append(f"--height-studs={height_studs}")
    if longest_studs is not None:
        options.append(f"--longest-studs={longest_studs}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    reports = []
    # Built beside the destination and renamed, so a failure leaves nothing half-written.
    with tempfile.TemporaryDirectory(prefix=".roblox-", dir=dest.parent) as tmp:
        work = Path(tmp)
        built = work / "out"
        built.mkdir()
        for name, mesh in meshes.items():
            out = built / name if name else built / "model"
            log = work / f"{name or 'model'}.log"
            try:
                procs.run([mlx_venv_python(), SCRIPT, mesh, out, *options], log, timeout_s=TIMEOUT_S)
            except Exception as e:
                text = log.read_text(errors="replace") if log.exists() else ""
                why = next((l.removeprefix("ROBLOX_ERROR ") for l in text.splitlines()
                            if l.startswith("ROBLOX_ERROR ")), text.strip().splitlines()[-1] if text.strip() else str(e))
                raise RobloxError(f"{name or mesh.name}: {why}") from e
            reports.append({"name": name or mesh.stem, **json.loads((out / "check.json").read_text(encoding="utf-8"))})
        if list(meshes) == [""]:
            built = built / "model"
        if (package / "LICENSES.md").exists():
            shutil.copy2(package / "LICENSES.md", built / "LICENSES.md")
        built.rename(dest)
    return {"folder": str(dest), "models": reports, "passed": all(r["passed"] for r in reports)}
