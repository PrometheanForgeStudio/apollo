"""Look at a version and take it elsewhere: renders, checks and converted files.

The scripts in tools/kiln/ are blender-kiln's (MIT). Nothing here changes a version: renders and
reports go to <asset>/reviews/<version>/, converted files to <asset>/outputs/<version>/.
"""

from __future__ import annotations

import shutil
import zipfile
from pathlib import Path

from tools.core import finishes, glb, gltf_validator_setup, gltfpack_setup, procs, threemf, usd_check_setup
from tools.core.assets import Library
from tools.core.providers.blender import blender_exe, script_error
from tools.core.storage import now, read_json, write_json

KILN = Path(__file__).resolve().parents[1] / "kiln"
CHECKS = ("views", "closeups", "uv", "print", "fidelity", "projection", "inspect", "motion", "frames", "gltf")
VIEWS = ("front", "back", "left", "right", "top", "under", "q1", "q2", "q3", "q4")
FORMATS = ("glb", "fbx", "usdz", "stl", "stl-parts", "3mf", "stl-flat", "coupon", "lods", "web", "meshopt",
           "ktx2", "blend")
# What a format's file is called, where "<asset>.<format>" would not do.
NAMES = {"stl-flat": "{asset}-flat.stl", "coupon": "fit-coupon.zip", "lods": "{asset}-lods.zip", "web": "{asset}-web.glb",
         "meshopt": "{asset}-meshopt.glb", "ktx2": "{asset}-ktx2.glb",
         "stl-parts": "{asset}-parts.zip"}
TIMEOUT = 1800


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


def _blender(script: str, args: list, work: Path, ok: tuple[int, ...] = (0,)) -> str:
    exe = blender_exe()
    if not exe:
        raise ValueError("Blender not found (install Blender 4.2+ or set APOLLO_BLENDER)")
    log = work / "blender.log"
    log.unlink(missing_ok=True)
    try:
        procs.run([exe, "-b", "--factory-startup", "--python-exit-code", "1", "--python", KILN / script,
                   "--", *args], log, cwd=work, timeout_s=TIMEOUT)
    except procs.ProcessFailed as e:
        if e.returncode not in ok:    # print_check says FAIL with exit 3
            # The scripts say why on a line of their own: "fidelity_check: ..." or "FAILED ...".
            text = e.tail or ""
            why = [ln for ln in text.splitlines() if ln.startswith((f"{Path(script).stem}:", "FAILED"))]
            raise ValueError(why[-1][:500] if why else f"{script} failed: {script_error(text) or 'see ' + str(log)}") from None
    return log.read_text(encoding="utf-8", errors="replace")


def to_png(picture: Path, out: Path, work: Path) -> None:
    _blender(str(Path(__file__).parent / "blender_scripts" / "to_png.py"), [picture, out], work)


def to_glb(model: Path, out: Path, work: Path) -> None:
    """A downloaded glTF or GLB as one GLB, through Blender."""
    _blender(str(Path(__file__).parent / "blender_scripts" / "to_glb.py"), [model, out], work)


def _studio_light(work: Path) -> Path:
    """One of the lights Blender ships. Blender says where: the program found may be a launcher."""
    log = work / "where.log"
    log.unlink(missing_ok=True)
    procs.run([blender_exe(), "-b", "--factory-startup", "--python-expr",
               "import bpy; print('APOLLO_LIGHT', bpy.utils.system_resource('DATAFILES'))"],
              log, cwd=work, timeout_s=120)
    for line in log.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.startswith("APOLLO_LIGHT "):
            light = Path(line.split(" ", 1)[1]) / "studiolights" / "world" / "studio.exr"
            if light.is_file():
                return light
    raise ValueError("Blender's studio light was not found")


def inspect_file(model: Path, work: Path) -> dict:
    """What is in a model file: nothing is changed, and nothing is added to the library."""
    out = work / "inspect.json"
    out.unlink(missing_ok=True)
    _blender(Path(__file__).parent / "blender_scripts" / "inspect_model.py", [model.resolve(), out], work)
    return read_json(out)


def look_at_reference(library: Library, asset_id: str, box: list[float]) -> dict:
    """Part of the reference picture, enlarged. `box` is left, top, right, bottom, from 0 to 1."""
    reference = reference_of(library, asset_id)
    if not reference:
        raise ValueError("this asset has no reference picture")
    if len(box) != 4 or not (0 <= box[0] < box[2] <= 1 and 0 <= box[1] < box[3] <= 1):
        raise ValueError("a crop is left, top, right, bottom, each from 0 to 1, left < right and top < bottom")
    work = library.asset_dir(asset_id) / "reviews" / "reference"
    work.mkdir(parents=True, exist_ok=True)
    script = Path(__file__).parent / "blender_scripts" / "crop_picture.py"
    _blender(script, [reference, work / "crop.png", work / "crop.json", *box], work)
    return {"report": read_json(work / "crop.json"), "image": str(work / "crop.png")}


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
    report: dict = {}
    if kind == "views":
        _blender("review_sheet.py", [model, "--out", work / "views.png", "--res", "500"], work)
    elif kind == "frames":
        shutil.rmtree(work / kind, ignore_errors=True)
        (work / kind).mkdir()
        asked = work / kind / "args.json"
        write_json(asked, {"out": str(work / kind), "clip": options.get("clip"), "frames": options.get("frames"),
                           "views": options.get("views"), "mode": options.get("mode")})
        _blender(Path(__file__).parent / "blender_scripts" / "clip_frames.py", [model, asked], work)
        report = read_json(work / kind / "clip.json")
    elif kind == "gltf":            # the file against the glTF standard
        report = gltf_validator_setup.validate(model)
        write_json(work / "gltf.json", report)
    elif kind == "inspect":
        report = inspect_file(model, work)
    elif kind == "motion":          # feet, floor, skin through skin and loop seam of every clip
        (work / "motion.json").unlink(missing_ok=True)
        _blender("measure_clips.py", [model, work / "motion.json"], work)
        report = read_json(work / "motion.json")
    elif kind == "closeups":
        shutil.rmtree(work / kind, ignore_errors=True)
        _blender("review_renders.py", [model, "--out", work / kind, "--res", "700", *_closeup_args(options)], work)
    elif kind == "uv":
        (work / "uv.json").unlink(missing_ok=True)
        try:
            _blender("uv_check.py", [model, "--json", work / "uv.json"], work)
        except ValueError:
            # It exits 1 for a failing model as well as for an error: the report tells them apart.
            if not (work / "uv.json").is_file():
                raise
        report = read_json(work / "uv.json")
    elif kind == "print":
        if process not in ("fdm", "resin"):
            raise ValueError("process is fdm or resin")
        parts, extra = _print_options(library, asset_id, work, options)
        _blender("print_check.py", [model, *parts, "--process", process, *extra, "--json", work / "print.json"],
                 work, ok=(0, 3))
        report = read_json(work / "print.json")
    else:
        reference = reference_of(library, asset_id)
        if not reference:
            raise ValueError("this asset has no reference picture")
        hdri = _studio_light(work)
        args = ["--reference", reference, "--model", model, "--hdri", hdri, "--out", work / kind]
        # fidelity_check reads pairs, photo_project argparse: both take the two words
        turned = ["--azimuth", str(float(azimuth)), "--elevation", str(float(elevation))]
        if kind == "fidelity":
            shutil.rmtree(work / kind, ignore_errors=True)
            _blender("fidelity_check.py", [*args, *turned], work, ok=(0, 3))
            report = read_json(work / kind / "fidelity.json")
        else:    # the picture's own pixels onto the model: a new file, kept by the server as a version
            shutil.rmtree(work / kind, ignore_errors=True)
            extra = []
            if options.get("exclude"):
                extra += ["--exclude", *[str(v) for v in options["exclude"]]]
            if options.get("erase_stencil"):
                extra += ["--erase-stencil", *[str(v) for v in options["erase_stencil"]]]
            if options.get("facing"):
                extra += ["--facing", str(float(options["facing"]))]
            _blender("photo_project.py", [*args, *turned, *extra], work)
            made = next(iter((work / kind).glob("*_projected.glb")), None)
            if not made:
                raise ValueError(f"nothing was written; see {work / 'blender.log'}")
            report = read_json(work / kind / "photo_project.json") | {"model": str(made)}
    wanted = {"views": ("views.png", "views_clay.png"), "projection": ("photo_view.png", "other_angles.png")}
    # The two comparisons go first: an agent is shown only the first few pictures.
    images = sorted((p for p in work.rglob("*.png")
                     if p.name in wanted.get(kind, ()) or kind in ("fidelity", "closeups", "frames") and kind in p.parts),
                    key=lambda p: (p.name not in ("overlay.png", "side_by_side.png"), p))
    return {"kind": kind, "version": version, "report": report, "images": [str(p) for p in images[:12]]}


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
    if to == "glb":
        shutil.copy2(model, partial)
    elif to in ("fbx", "usdz"):
        _blender(f"glb_to_{to}.py", [model, partial], work)
    elif to == "stl-flat":
        threemf.glb_to_stl(model, work / "rough.stl")
        _blender("flatten.py", [work / "rough.stl", "--out", partial, "--json", work / "flatten.json"],
                 work, ok=(0, 3))
    elif to == "coupon":    # a test print that measures this printer's clearance; not of the model
        _blender("fit_coupon.py", ["--out", work / "coupon", *_coupon_args(options or {})], work)
        with zipfile.ZipFile(partial, "w", zipfile.ZIP_DEFLATED) as z:
            for name in ("fit_holes.stl", "fit_peg.stl"):
                z.write(work / "coupon" / name, name)
    elif to in ("meshopt", "ktx2"):
        gltfpack_setup.pack(model, partial, ktx2=to == "ktx2")
    elif to == "blend":
        _blender(Path(__file__).parent / "blender_scripts" / "to_blend.py", [model, partial], work)
    elif to == "stl-parts":
        threemf.glb_to_stl_parts(model, partial)
    elif to == "web":
        most = (options or {}).get("max_texture")
        if most is not None and not 64 <= int(most) <= 8192:
            raise ValueError("max_texture is from 64 to 8192")
        _blender(Path(__file__).parent / "blender_scripts" / "web_copy.py",
                 [model, partial, *([int(most)] if most is not None else [])], work)
        finishes.carry_over(model, partial)    # Blender's export knows no variants
    elif to == "lods":
        script = Path(__file__).parent / "blender_scripts" / "lods.py"    # absolute: not a Kiln one
        _blender(script, [model, work / "lods"], work)
        with zipfile.ZipFile(partial, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(model, "lod0.glb")
            for name in ("lod1.glb", "lod2.glb"):
                z.write(work / "lods" / name, name)
    else:
        (threemf.glb_to_stl if to == "stl" else threemf.glb_to_3mf)(model, partial)
    if not partial.is_file() or not partial.stat().st_size:
        raise ValueError(f"nothing was written; see {work / 'blender.log'}")
    partial.replace(out)
    write_json(work / "licence.json", record.get("licence") or {"classification": "unknown"})
    made = {"format": to, "version": version, "path": str(out), "bytes": out.stat().st_size,
            "licence": (record.get("licence") or {}).get("classification", "unknown")}
    if to == "stl-flat" and (work / "flatten.json").is_file():
        made["report"] = read_json(work / "flatten.json")
    if to == "usdz":
        said = usd_check_setup.check(out)
        if not said:
            try:    # advice about a file that is already written: it never takes the file away
                said = _blender(Path(__file__).parent / "blender_scripts" / "check_usdz.py", [out], work)
            except ValueError:
                said = ""
        made["warnings"] = [ln[len("ARKIT FAIL "):] for ln in said.splitlines() if ln.startswith("ARKIT FAIL ")]
        made["arkit_checked"] = "ARKIT ok" in said or bool(made["warnings"])
        made["arkit_skipped"] = [ln[len("ARKIT skipped "):] for ln in said.splitlines() if ln.startswith("ARKIT skipped ")]
    return made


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
