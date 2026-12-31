"""Look at a version: renders and reports, kept in <asset>/reviews/<version>/."""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from muse.models.gltf_validator import install as gltf_validator_setup
from hephaestus.assets import Library
from muse.outputs.blender import SCRIPTS, inspect_file, run_script, studio_light
from muse.outputs.source import model_of, reference_of
from hephaestus.storage import read_json, write_json


VIEWS = ("front", "back", "left", "right", "top", "under", "q1", "q2", "q3", "q4")


@dataclass
class _Job:
    """One check of one version."""
    library: Library
    asset_id: str
    model: Path
    work: Path             # the version's reviews folder
    kind: str
    process: str
    azimuth: float
    elevation: float
    options: dict


def _views(job: _Job) -> dict:
    run_script("review_sheet.py", [job.model, "--out", job.work / "views.png", "--res", "500"], job.work)
    return {}


def _frames(job: _Job) -> dict:
    folder = job.work / job.kind
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir()
    asked = folder / "args.json"
    write_json(asked, {"out": str(folder), "clip": job.options.get("clip"), "frames": job.options.get("frames"),
                       "views": job.options.get("views"), "mode": job.options.get("mode")})
    run_script(SCRIPTS / "clip_frames.py", [job.model, asked], job.work)
    return read_json(folder / "clip.json")


def _gltf(job: _Job) -> dict:
    """The file against the glTF standard."""
    report = gltf_validator_setup.validate(job.model)
    write_json(job.work / "gltf.json", report)
    return report


def _inspect(job: _Job) -> dict:
    return inspect_file(job.model, job.work)


def _motion(job: _Job) -> dict:
    """Feet, floor, skin through skin and loop seam of every clip."""
    (job.work / "motion.json").unlink(missing_ok=True)
    run_script("measure_clips.py", [job.model, job.work / "motion.json"], job.work)
    return read_json(job.work / "motion.json")


def _closeup_args(options: dict) -> list[str]:
    views = [v for v in options.get("views") or ["q1", "q3", "top", "under"]]
    if any(v not in VIEWS for v in views):
        raise ValueError(f"views are {', '.join(VIEWS)}")
    mode = options.get("mode") or "both"
    if mode not in ("matcap", "colour", "both"):
        raise ValueError("mode is matcap, colour or both")
    args = ["--views", ",".join(views), "--mode", mode]
    for spot in (options.get("close") or [])[:6]:
        numbers = [float(v) for v in spot]
        if len(numbers) not in (4, 6):
            raise ValueError("a close-up is x, y, z and size in millimetres, optionally azimuth and elevation")
        args.append("--close=" + ",".join(str(v) for v in numbers))
    return args


def _closeups(job: _Job) -> dict:
    shutil.rmtree(job.work / job.kind, ignore_errors=True)
    run_script("review_renders.py", [job.model, "--out", job.work / job.kind, "--res", "700",
                                     *_closeup_args(job.options)], job.work)
    return {}


def _uv(job: _Job) -> dict:
    report = job.work / "uv.json"
    report.unlink(missing_ok=True)
    try:
        run_script("uv_check.py", [job.model, "--json", report], job.work)
    except ValueError:
        # It exits 1 for a failing model as well as for an error: the report tells them apart.
        if not report.is_file():
            raise
    return read_json(report)


def _print_options(library: Library, asset_id: str, work: Path, options: dict) -> tuple[list[Path], list[str]]:
    """The other parts of an assembly, and print_check's arguments."""
    parts, extra = [], []
    for named in options.get("assembly") or []:
        other, _, ver = str(named).partition("/")
        parts.append(model_of(library, other, ver)[1])
    if options.get("height_mm"):
        extra += ["--height-mm", str(float(options["height_mm"]))]
    if options.get("parts"):
        extra += ["--parts", str(int(options["parts"]))]
    if options.get("brim_mm"):
        extra += ["--brim-mm", str(float(options["brim_mm"]))]
    if options.get("supports"):
        extra += ["--supports"]
    if options.get("against_version"):
        if parts:
            raise ValueError("compare the parts of an assembly with their originals one at a time")
        extra += ["--reference", str(model_of(library, asset_id, str(options["against_version"]))[1])]
    slicer = shutil.which("prusa-slicer") or shutil.which("PrusaSlicer")
    if options.get("slice"):
        if not slicer:
            raise ValueError("PrusaSlicer is not on this machine's PATH, so nothing was sliced")
        extra += ["--slicer", slicer]
    return parts, extra


def _print(job: _Job) -> dict:
    if job.process not in ("fdm", "resin"):
        raise ValueError("process is fdm or resin")
    parts, extra = _print_options(job.library, job.asset_id, job.work, job.options)
    run_script("print_check.py", [job.model, *parts, "--process", job.process, *extra,
                                  "--json", job.work / "print.json"], job.work, ok=(0, 3))
    return read_json(job.work / "print.json")


def _against_reference(job: _Job) -> list:
    """What fidelity_check and photo_project both read. Both take two words for an angle: one reads
    pairs, the other argparse."""
    reference = reference_of(job.library, job.asset_id)
    if not reference:
        raise ValueError("this asset has no reference picture")
    return ["--reference", reference, "--model", job.model, "--hdri", studio_light(job.work),
            "--out", job.work / job.kind, "--azimuth", str(float(job.azimuth)), "--elevation", str(float(job.elevation))]


def _fidelity(job: _Job) -> dict:
    args = _against_reference(job)
    shutil.rmtree(job.work / job.kind, ignore_errors=True)
    run_script("fidelity_check.py", args, job.work, ok=(0, 3))
    return read_json(job.work / job.kind / "fidelity.json")


def _projection(job: _Job) -> dict:
    """The picture's own pixels onto the model: a new file, kept by the server as a version."""
    args = _against_reference(job)
    shutil.rmtree(job.work / job.kind, ignore_errors=True)
    extra = []
    if job.options.get("exclude"):
        extra += ["--exclude", *[str(v) for v in job.options["exclude"]]]
    if job.options.get("erase_stencil"):
        extra += ["--erase-stencil", *[str(v) for v in job.options["erase_stencil"]]]
    if job.options.get("facing"):
        extra += ["--facing", str(float(job.options["facing"]))]
    run_script("photo_project.py", [*args, *extra], job.work)
    made = next(iter((job.work / job.kind).glob("*_projected.glb")), None)
    if not made:
        raise ValueError(f"nothing was written; see {job.work / 'blender.log'}")
    return read_json(job.work / job.kind / "photo_project.json") | {"model": str(made)}


_KINDS: dict[str, Callable[[_Job], dict]] = {
    "views": _views, "closeups": _closeups, "uv": _uv, "print": _print, "fidelity": _fidelity,
    "projection": _projection, "inspect": _inspect, "motion": _motion, "frames": _frames, "gltf": _gltf}
CHECKS = tuple(_KINDS)


def check(library: Library, asset_id: str, version: str, kind: str, process: str = "fdm",
          height_mm: float | None = None, azimuth: float = 0.0, elevation: float = 0.0,
          options: dict | None = None) -> dict:
    options = dict(options or {})
    if height_mm:
        options["height_mm"] = height_mm
    if kind not in CHECKS:
        raise ValueError(f"check must be one of {', '.join(CHECKS)}")
    _, model = model_of(library, asset_id, version)
    work = library.asset_dir(asset_id) / "reviews" / version
    work.mkdir(parents=True, exist_ok=True)
    report = _KINDS[kind](_Job(library, asset_id, model, work, kind, process, azimuth, elevation, options))
    wanted = {"views": ("views.png", "views_clay.png"), "projection": ("photo_view.png", "other_angles.png")}
    # The two comparisons go first: an agent is shown only the first few pictures.
    images = sorted((p for p in work.rglob("*.png")
                     if p.name in wanted.get(kind, ()) or kind in ("fidelity", "closeups", "frames") and kind in p.parts),
                    key=lambda p: (p.name not in ("overlay.png", "side_by_side.png"), p))
    return {"kind": kind, "version": version, "report": report, "images": [str(p) for p in images[:12]]}
