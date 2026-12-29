"""Which files a run from the web may read."""

from __future__ import annotations

import json
import struct
from pathlib import Path
from urllib.parse import unquote

from tools.core.pipeline import PlanError, Stage
from tools.core.pipelines.steps.copy_model import copy_model
from tools.core.providers.importer import MODELS


def _glb_uris(path: Path) -> list[str]:
    """The files a GLB says it needs beside itself."""
    with open(path, "rb") as f:
        head = f.read(20)
        if len(head) < 20 or head[:4] != b"glTF" or head[16:20] != b"JSON":
            raise ValueError(f"{path.name} is not a GLB")
        doc = json.loads(f.read(struct.unpack("<I", head[12:16])[0]).rstrip(b" \x00"))
    return [
        str(item["uri"])
        for key in ("buffers", "images")
        for item in doc.get(key) or []
        if item.get("uri") and not str(item["uri"]).startswith("data:")
    ]


def refuse_files(stages: list[Stage], roots: list[str]) -> None:
    """Raise PlanError unless every file these stages would import is inside `roots`.

    Other model formats than GLB name files of their own, which Blender would follow anywhere,
    so they are left to the command line."""
    inside = [Path(r).expanduser().resolve() for r in roots]

    def check(path: Path, stage: str) -> Path:
        real = path.expanduser().resolve()
        if not any(real.is_relative_to(root) for root in inside):
            raise PlanError(f"{stage}: {path} is not inside the project; run it from the command line")
        return real

    for stage in stages:
        # These two read files of their own choosing, so a run from the web cannot give them any.
        if stage.capability == "mesh.generate.addon" and str(stage.params.get("inputs") or "").strip():
            raise PlanError(f"{stage.id}: an add-on's inputs can name any file; run it from the command line")
        if stage.capability == "mesh.compile.from-text" and stage.params.get("source"):
            raise PlanError(f"{stage.id}: a Kiln source file is compiled as written; run it from the command line")
        copied = stage.builtin is copy_model and not stage.params.get("from_asset") and stage.params.get("path")
        if stage.capability != "source.import" and not copied:
            continue
        path = check(Path(str(stage.params.get("path") or "")), stage.id)
        suffix = path.suffix.lower()
        if suffix in MODELS and suffix != ".glb":
            raise PlanError(
                f"{stage.id}: a {suffix} file can name files anywhere; use a .glb, or run it from the command line"
            )
        if suffix == ".glb" and path.is_file():
            try:
                uris = _glb_uris(path)
            except (ValueError, OSError) as e:
                raise PlanError(f"{stage.id}: {e}") from None
            for uri in uris:
                check(path.parent / unquote(uri), stage.id)
