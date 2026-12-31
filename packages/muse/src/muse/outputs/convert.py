"""Take a version elsewhere: one converted file, kept in <asset>/outputs/<version>/."""

from __future__ import annotations

import shutil
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from muse import finishes, threemf
from muse.models.gltfpack import install as gltfpack_setup
from muse.models.usd_check import install as usd_check_setup
from hephaestus.assets import Library
from muse.outputs.blender import SCRIPTS, run_script
from muse.outputs.source import model_of
from hephaestus.storage import read_json, write_json


# What a format's file is called, where "<asset>.<format>" would not do.
NAMES = {"stl-flat": "{asset}-flat.stl", "coupon": "fit-coupon.zip", "lods": "{asset}-lods.zip", "web": "{asset}-web.glb",
         "meshopt": "{asset}-meshopt.glb", "ktx2": "{asset}-ktx2.glb",
         "stl-parts": "{asset}-parts.zip"}

@dataclass
class _Job:
    """One file to write."""
    model: Path
    partial: Path          # where to write it
    work: Path             # the version's outputs folder
    options: dict | None


def _as_it_is(job: _Job) -> None:
    shutil.copy2(job.model, job.partial)


def _through_kiln(script: str) -> Callable[[_Job], None]:
    return lambda job: run_script(script, [job.model, job.partial], job.work)


def _stl_flat(job: _Job) -> None:
    threemf.glb_to_stl(job.model, job.work / "rough.stl")
    run_script("flatten.py", [job.work / "rough.stl", "--out", job.partial, "--json", job.work / "flatten.json"],
               job.work, ok=(0, 3))


def _coupon_args(options: dict) -> list:
    args: list = []
    shape = options.get("shape") or "diamond"
    if shape not in ("diamond", "round"):
        raise ValueError("the coupon's shape is diamond or round")
    args += ["--shape", shape]
    for key, flag in (("peg_mm", "--peg-mm"), ("depth_mm", "--depth-mm"), ("chamfer_mm", "--chamfer-mm")):
        if options.get(key) is not None:
            args += [flag, str(float(options[key]))]
    if options.get("clear_mm"):
        args += ["--clear-mm", *[str(float(v)) for v in options["clear_mm"][:8]]]
    return args


def _coupon(job: _Job) -> None:
    """A test print that measures this printer's clearance; not of the model."""
    run_script("fit_coupon.py", ["--out", job.work / "coupon", *_coupon_args(job.options or {})], job.work)
    with zipfile.ZipFile(job.partial, "w", zipfile.ZIP_DEFLATED) as z:
        for name in ("fit_holes.stl", "fit_peg.stl"):
            z.write(job.work / "coupon" / name, name)


def _blend(job: _Job) -> None:
    run_script(SCRIPTS / "to_blend.py", [job.model, job.partial], job.work)


def _web(job: _Job) -> None:
    most = (job.options or {}).get("max_texture")
    if most is not None and not 64 <= int(most) <= 8192:
        raise ValueError("max_texture is from 64 to 8192")
    run_script(SCRIPTS / "web_copy.py", [job.model, job.partial, *([int(most)] if most is not None else [])], job.work)
    finishes.carry_over(job.model, job.partial)    # Blender's export knows no variants


def _lods(job: _Job) -> None:
    run_script(SCRIPTS / "lods.py", [job.model, job.work / "lods"], job.work)
    with zipfile.ZipFile(job.partial, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(job.model, "lod0.glb")
        for name in ("lod1.glb", "lod2.glb"):
            z.write(job.work / "lods" / name, name)


_WRITERS: dict[str, Callable[[_Job], object]] = {
    "glb": _as_it_is,
    "fbx": _through_kiln("glb_to_fbx.py"),
    "usdz": _through_kiln("glb_to_usdz.py"),
    "stl": lambda job: threemf.glb_to_stl(job.model, job.partial),
    "stl-parts": lambda job: threemf.glb_to_stl_parts(job.model, job.partial),
    "3mf": lambda job: threemf.glb_to_3mf(job.model, job.partial),
    "stl-flat": _stl_flat,
    "coupon": _coupon,
    "lods": _lods,
    "web": _web,
    "meshopt": lambda job: gltfpack_setup.pack(job.model, job.partial, ktx2=False),
    "ktx2": lambda job: gltfpack_setup.pack(job.model, job.partial, ktx2=True),
    "blend": _blend,
}
FORMATS = tuple(_WRITERS)


def _usdz_report(out: Path, work: Path) -> dict:
    """What Apple's AR Quick Look rules say of a written USDZ."""
    said = usd_check_setup.check(out)
    if not said:
        try:    # advice about a file that is already written: it never takes the file away
            said = run_script(SCRIPTS / "check_usdz.py", [out], work)
        except ValueError:
            said = ""
    warnings = [ln[len("ARKIT FAIL "):] for ln in said.splitlines() if ln.startswith("ARKIT FAIL ")]
    return {"warnings": warnings, "arkit_checked": "ARKIT ok" in said or bool(warnings),
            "arkit_skipped": [ln[len("ARKIT skipped "):] for ln in said.splitlines() if ln.startswith("ARKIT skipped ")]}


def convert(library: Library, asset_id: str, version: str, to: str, finish: str | None = None,
            options: dict | None = None) -> dict:
    """One output file, with the licences beside it. With `finish`, a GLB or USDZ showing that one."""
    if to not in FORMATS:
        raise ValueError(f"format must be one of {', '.join(FORMATS)}")
    record, model = model_of(library, asset_id, version)
    work = library.asset_dir(asset_id) / "outputs" / version
    work.mkdir(parents=True, exist_ok=True)
    out = work / NAMES.get(to, "{asset}." + to).format(asset=asset_id)
    if finish:
        if to not in ("glb", "usdz"):
            raise ValueError("a single finish can be written as glb or usdz")
        names = finishes.variant_names(model)
        if finish not in names:
            raise ValueError(f"no finish {finish!r}; this model has: {', '.join(names) or 'none'}")
        out = out.with_name(f"{out.stem}-finish-{names.index(finish)}{out.suffix}")
        finishes.only(model, work / "finish.glb", finish)
        model = work / "finish.glb"
    partial = work / f"partial{out.suffix}"   # only moved into place once it is whole
    partial.unlink(missing_ok=True)
    _WRITERS[to](_Job(model, partial, work, options))
    if not partial.is_file() or not partial.stat().st_size:
        raise ValueError(f"nothing was written; see {work / 'blender.log'}")
    partial.replace(out)
    write_json(work / "licence.json", record.get("licence") or {"classification": "unknown"})
    made = {"format": to, "version": version, "path": str(out), "bytes": out.stat().st_size,
            "licence": (record.get("licence") or {}).get("classification", "unknown")}
    if to == "stl-flat" and (work / "flatten.json").is_file():
        made["report"] = read_json(work / "flatten.json")
    if to == "usdz":
        made.update(_usdz_report(out, work))
    return made
