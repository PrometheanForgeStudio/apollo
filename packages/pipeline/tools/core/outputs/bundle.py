"""Several outputs of a version in one zip, with a sheet saying what each is."""

from __future__ import annotations

import zipfile
from pathlib import Path

from tools.core import glb
from tools.core.assets import Library
from tools.core.outputs.convert import FORMATS, convert
from tools.core.outputs.source import model_of
from tools.core.storage import now


USES = {
    "glb": "the model as it is: previews, three.js, engines",
    "web": "a website: Draco and WebP, so the loader must read both",
    "meshopt": "a website or engine that reads EXT_meshopt_compression",
    "ktx2": "GPU-ready textures (KHR_texture_basisu) with meshopt geometry: the loader needs a KTX2 transcoder",
    "fbx": "Unity and Unreal",
    "usdz": "iPhone, iPad and Vision Pro, in AR",
    "stl": "3D printing, one piece, in millimetres",
    "stl-parts": "3D printing, one file for each part, in millimetres",
    "3mf": "3D printing: every part, in millimetres",
    "stl-flat": "3D printing, nearly flat faces made flat",
    "coupon": "a test print that measures your printer's clearance",
    "lods": "the model with half and quarter triangle copies",
    "blend": "to go on working in Blender",
}


def bundle(library: Library, asset_id: str, version: str, formats: list[str],
           options: dict | None = None) -> dict:
    """The chosen outputs in one zip, with a sheet saying what each file is for, its size, the
    model's triangles and size, and the licences."""
    chosen = list(dict.fromkeys(formats))
    if not chosen or any(f not in FORMATS for f in chosen):
        raise ValueError(f"choose formats from {', '.join(FORMATS)}")
    record, model = model_of(library, asset_id, version)
    made = [convert(library, asset_id, version, to, options=options) for to in chosen]
    report = glb.read(model)
    licence = record.get("licence") or {}
    lines = [f"# {library.get(asset_id)['name']} {version}", "",
             f"Prepared with Apollo on {now()[:10]}. {report.triangles} triangles"
             + (f", {report.size[0]:.3f} × {report.size[2]:.3f} × {report.size[1]:.3f} m (width × depth × height)."
                if report.size else "."), "", "| File | For | Bytes |", "|---|---|---|"]
    lines += [f"| {Path(m['path']).name} | {USES[m['format']]} | {m['bytes']} |" for m in made]
    lines += ["", f"## Licences: {licence.get('classification', 'unknown')}", "",
              *(f"- {c['component']}: {c['classification']} {c.get('source_url') or ''}".rstrip()
                for c in licence.get("components", [])),
              *(f"- Condition: {c}" for c in licence.get("conditions", [])), "",
              "This is what Apollo recorded. It is not legal advice; unknown means nobody has checked."]
    out = library.asset_dir(asset_id) / "outputs" / version / f"{asset_id}-{version}.zip"
    partial = out.with_name("partial.zip")
    with zipfile.ZipFile(partial, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("README.md", "\n".join(lines) + "\n")
        for m in made:
            z.write(m["path"], Path(m["path"]).name)
    partial.replace(out)
    return {"format": "bundle", "version": version, "path": str(out), "bytes": out.stat().st_size,
            "files": [Path(m["path"]).name for m in made], "licence": licence.get("classification", "unknown")}
