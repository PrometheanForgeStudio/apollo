"""Look at a version and take it elsewhere: renders, checks and converted files.

The scripts in tools/kiln/ are blender-kiln's (MIT). Nothing here changes a version: renders and
reports go to <asset>/reviews/<version>/, converted files to <asset>/outputs/<version>/.
"""

from __future__ import annotations

import shutil
import zipfile
from pathlib import Path

from tools.core import procs, threemf
from tools.core.assets import Library
from tools.core.providers.blender import blender_exe, script_error
from tools.core.storage import read_json, write_json

KILN = Path(__file__).resolve().parents[1] / "kiln"
CHECKS = ("views", "uv", "print", "fidelity", "projection")
FORMATS = ("glb", "fbx", "usdz", "stl", "3mf", "stl-flat", "coupon", "lods", "web")
# What a format's file is called, where "<asset>.<format>" would not do.
NAMES = {"stl-flat": "{asset}-flat.stl", "coupon": "fit-coupon.zip", "lods": "{asset}-lods.zip", "web": "{asset}-web.glb"}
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


def check(library: Library, asset_id: str, version: str, kind: str, process: str = "fdm",
          height_mm: float | None = None, azimuth: float = 0.0, elevation: float = 0.0) -> dict:
    if kind not in CHECKS:
        raise ValueError(f"check must be one of {', '.join(CHECKS)}")
    _, model = model_of(library, asset_id, version)
    work = library.asset_dir(asset_id) / "reviews" / version
    work.mkdir(parents=True, exist_ok=True)
    report: dict = {}
    if kind == "views":
        _blender("review_sheet.py", [model, "--out", work / "views.png", "--res", "500"], work)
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
        extra = ["--height-mm", str(float(height_mm))] if height_mm else []
        _blender("print_check.py", [model, "--process", process, *extra, "--json", work / "print.json"],
                 work, ok=(0, 3))
        report = read_json(work / "print.json")
    else:
        reference = reference_of(library, asset_id)
        if not reference:
            raise ValueError("this asset has no reference picture")
        hdri = _studio_light(work)
        args = ["--reference", reference, "--model", model, "--hdri", hdri, "--out", work / kind]
        if kind == "fidelity":
            _blender("fidelity_check.py", args, work, ok=(0, 3))
            report = read_json(work / kind / "fidelity.json")
        else:    # the picture's own pixels onto the model: a new file, kept by the server as a version
            shutil.rmtree(work / kind, ignore_errors=True)
            _blender("photo_project.py",
                     [*args, f"--azimuth={float(azimuth)}", f"--elevation={float(elevation)}"], work)
            made = next(iter((work / kind).glob("*_projected.glb")), None)
            if not made:
                raise ValueError(f"nothing was written; see {work / 'blender.log'}")
            report = read_json(work / kind / "photo_project.json") | {"model": str(made)}
    wanted = {"views": ("views.png", "views_clay.png"), "projection": ("photo_view.png", "other_angles.png")}
    images = sorted(p for p in work.rglob("*.png")
                    if p.name in wanted.get(kind, ()) or kind == "fidelity" and "fidelity" in p.parts)
    return {"kind": kind, "version": version, "report": report, "images": [str(p) for p in images[:4]]}


def convert(library: Library, asset_id: str, version: str, to: str) -> dict:
    """One output file, with the licences beside it."""
    if to not in FORMATS:
        raise ValueError(f"format must be one of {', '.join(FORMATS)}")
    record, model = model_of(library, asset_id, version)
    work = library.asset_dir(asset_id) / "outputs" / version
    work.mkdir(parents=True, exist_ok=True)
    out = work / NAMES.get(to, "{asset}." + to).format(asset=asset_id)
    partial = work / f"partial{out.suffix}"   # only moved into place once it is whole
    partial.unlink(missing_ok=True)
    if to == "glb":
        shutil.copy2(model, partial)
    elif to in ("fbx", "usdz"):
        _blender(f"glb_to_{to}.py", [model, partial], work)
    elif to == "stl-flat":
        threemf.glb_to_stl(model, work / "rough.stl")
        _blender("flatten.py", [work / "rough.stl", "--out", partial], work, ok=(0, 3))
    elif to == "coupon":    # a test print that measures this printer's clearance; not of the model
        _blender("fit_coupon.py", ["--out", work / "coupon"], work)
        with zipfile.ZipFile(partial, "w", zipfile.ZIP_DEFLATED) as z:
            for name in ("fit_holes.stl", "fit_peg.stl"):
                z.write(work / "coupon" / name, name)
    elif to == "web":
        _blender(Path(__file__).parent / "blender_scripts" / "web_copy.py", [model, partial], work)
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
    return {"format": to, "version": version, "path": str(out), "bytes": out.stat().st_size,
            "licence": (record.get("licence") or {}).get("classification", "unknown")}
