"""`tileset-2d` and `texture-pbr`: tiles and materials, checked and loaded in Godot."""

from __future__ import annotations

import json
import random
import shutil

from tools.core.pipeline import ParamSpec, Pipeline, RunState, Stage, StageFailed
from tools.core.pipelines.builtin.sprite_2d import PICTURE_LICENCES
from tools.core.pipelines.steps.package import licences_md
from tools.core.pipelines.builtin.views import picture_provider
from tools.core.pipelines.params import ranged, required
from tools.core.pipelines.steps.sprite_parts import sprite_preview as _preview
from tools.core.pipelines.steps.versions import stage_of
from tools.core.providers import StageContext, StageOutput
from tools.core.storage import now, read_json, slug
from tools.core import validation

FILES = {"tiles": ("atlas", "resource", "layout"),
         "maps": ("albedo", "height", "normal", "roughness", "resource", "layout")}


def _choice(p: dict, name: str, choices: tuple[str, ...], default: str) -> str:
    value = str(p.get(name) or default)
    if value not in choices:
        raise ValueError(f"{name} must be one of {', '.join(choices)}, not {value!r}")
    return value


def _fraction(p: dict, name: str, default: float, high: float = 1.0) -> float:
    given = p.get(name)
    value = default if given in (None, "") else float(given)
    if not 0 <= value <= high:
        raise ValueError(f"{name} must be between 0 and {high}, not {value}")
    return value


# The words put around what is asked for, so that the picture suits its use.
TILE_FRAME = "{}, top-down game ground texture filling the whole picture, evenly lit, no border, no objects"
PIXEL_TILE_FRAME = TILE_FRAME + ", pixel art"
MATERIAL_FRAME = ("{}, flat surface material seen straight on, filling the whole picture, "
                  "even light, no shadows, no perspective")
FRAMES = (PIXEL_TILE_FRAME, TILE_FRAME, MATERIAL_FRAME)


def _pictures(p: dict, prompts: list[str], frame: str) -> tuple[list[Stage], list[str]]:
    """Stages that draw one picture a prompt, or bring the person's own."""
    if _choice(p, "source", ("prompt", "import"), "prompt") == "import":
        return [Stage("reference", capability="source.import", provider="file-import", title="Import the picture",
                      params={"path": required(p, "image", "a picture"),
                              "licence": p.get("image_licence") or "unknown",
                              "licence_note": p.get("licence_note") or ""}, marks="generated")], ["reference:source"]
    if not prompts:
        raise ValueError("say what to draw (prompt)")
    if p.get("seed") in (None, ""):
        p["seed"] = random.randrange(2 ** 31)
    painter = picture_provider(p, False)
    stages = [Stage(f"draw-{n}", capability="image.generate", provider=painter, title=f"Draw {what[:40]}",
                    marks="generated", timeout_s=1800,
                    params={"prompt": frame.format(what), "seed": int(p["seed"]) + n - 1, "width": 1024,
                            "height": 1024, "steps": 8 if painter == "qwen-image" else 4})
              for n, what in enumerate(prompts, 1)]
    return stages, [f"draw-{n}:image" for n in range(1, len(prompts) + 1)]


def _tail(p: dict, made: str, check, engine_inputs: dict[str, str]) -> list[Stage]:
    engine = _choice(p, "engine", ("godot", "generic"), "godot")
    stages = [
        Stage("preview", builtin=_preview, title="Preview",
              inputs={"image": f"{made}:atlas" if made == "tiles" else f"{made}:albedo"}),
        Stage("validate", builtin=check, title="Check", marks="validated",
              inputs={"layout": f"{made}:layout"}, approval="after"),
    ]
    if engine == "godot":
        stages += [
            Stage("engine-import", capability="engine.import-check.godot-resource", provider="godot-import",
                  title="Load it in Godot", inputs=engine_inputs, optional=True, timeout_s=900),
            Stage("engine-check", builtin=engine_verdict, title="Check the Godot load", marks="engine-verified",
                  inputs={"engine": "engine-import:report", "layout": f"{made}:layout"}, optional=True),
        ]
    stages.append(Stage("package", builtin=package_surface, title="Package",
                        inputs={"report": "validate:report", "layout": f"{made}:layout"},
                        marks="exported", approval="before"))
    return stages


def _finish(state: RunState, ctx: StageContext, report: validation.Report, key: str) -> StageOutput:
    out = ctx.work_dir / "validation.json"
    out.write_text(json.dumps(report.to_dict(), indent=2), encoding="utf-8")
    state.record[key] = {"profile": report.profile, "passed": report.passed, "counts": report.counts(),
                         "report": out.relative_to(state.version_dir).as_posix()}
    if not report.passed:
        raise StageFailed("validation failed: see the report")
    return StageOutput({"report": out}, kinds={"report": "report.json"}, metadata=report.counts())


def _seam_check(r: validation.Report, cid: str, label: str, found: dict, wanted: bool) -> None:
    worst = max(found.values(), key=lambda s: s["jump"] - s["typical"])
    clean = all(s["clean"] for s in found.values())
    # A tile that was never meant to repeat, like a corner or a wall end, is only told about.
    r.add(f"{cid}.seam", f"{label}: repeats without a seam", "warning" if wanted else "info",
          "pass" if clean else "fail", f"step of {worst['jump']}", f"about the step inside ({worst['typical']}) or less",
          "" if clean else "a line may show where it repeats")


def check_tiles(state: RunState, ctx: StageContext) -> StageOutput:
    layout = read_json(ctx.inputs["layout"])
    r = validation.Report("tileset-2d", str(ctx.inputs["layout"]))
    size = layout["tile_size"]
    r.add("tiles.count", "Tiles", "info", "pass", f"{len(layout['tiles'])} of {size}x{size}")
    r.add("tiles.block-size", "Tile size for texture compression", "warning",
          "pass" if size % 4 == 0 else "fail", size, "a multiple of 4")
    for n, tile in enumerate(layout["tiles"], 1):
        r.add(f"tile{n}.drawn", f"Tile {n}: has something in it", "error",
              "pass" if tile["shown"] else "fail", "drawn" if tile["shown"] else "empty", "drawn")
        _seam_check(r, f"tile{n}", f"Tile {n}", tile["seam"], layout["joined"])
    return _finish(state, ctx, r, "validation")


def check_maps(state: RunState, ctx: StageContext) -> StageOutput:
    layout = read_json(ctx.inputs["layout"])
    r = validation.Report("texture-pbr", str(ctx.inputs["layout"]))
    size = layout["size"]
    r.add("material.size", "Size is a power of two", "warning", "pass" if not size & (size - 1) else "fail",
          size, "256, 512, 1024, 2048 or 4096")
    for name, found in layout["maps"].items():
        r.add(f"{name}.size", f"{name}: size", "error", "pass" if found["size"] == [size, size] else "fail",
              "x".join(map(str, found["size"])), f"{size}x{size}")
        _seam_check(r, name, name, found["seam"], layout["joined"])
    r.add("material.estimated", "Where the maps come from", "info", "pass",
          "normal, height and roughness are estimated from brightness", "not measured")
    return _finish(state, ctx, r, "validation")


def engine_verdict(state: RunState, ctx: StageContext) -> StageOutput:
    found, layout = read_json(ctx.inputs["engine"]), read_json(ctx.inputs["layout"])
    load = found.get("load") or {}
    r = validation.Report("godot-import", str(ctx.inputs["engine"]))
    errors = found.get("errors") or []
    r.add("godot.errors", "No errors while loading", "error", "fail" if errors else "pass",
          "; ".join(errors[:3]) or "none", "none")
    r.add("godot.loaded", "The resource loads", "error", "pass" if load.get("loaded") else "fail",
          load.get("class") or "nothing", "a resource")
    if "tiles" in layout:
        r.add("godot.tiles", "Godot sees every tile", "error",
              "pass" if load.get("tiles") == len(layout["tiles"]) else "fail", load.get("tiles"), len(layout["tiles"]))
        r.add("godot.tile-size", "Tile size", "error",
              "pass" if load.get("tile_size") == [layout["tile_size"]] * 2 else "fail",
              load.get("tile_size"), [layout["tile_size"]] * 2)
    else:
        size = [layout["size"]] * 2
        for name in ("albedo", "normal", "roughness"):
            r.add(f"godot.{name}", f"Godot has the {name} map", "error",
                  "pass" if load.get(name) == size else "fail", load.get(name), size)
    return _finish(state, ctx, r, "engine_validation")


def package_surface(state: RunState, ctx: StageContext) -> StageOutput:
    record = state.record
    asset = state.library.get(record["asset_id"])
    engine = record["params"].get("engine") or "godot"
    made = stage_of(state, ctx.inputs["layout"])
    kind = "tiles" if "tiles" in read_json(ctx.inputs["layout"]) else "maps"
    name = slug(asset["name"])
    pkg = ctx.work_dir / name
    pkg.mkdir(parents=True)
    files, kinds = {}, {}
    for key in FILES[kind]:
        art = record["artifacts"][f"{made}:{key}"]
        files[key] = pkg / art["path"].rsplit("/", 1)[-1]
        shutil.copy2(state.version_dir / art["path"], files[key])
        kinds[key] = art["kind"]
    if engine != "godot":
        files.pop("resource").unlink()
        kinds.pop("resource")
    main = record["artifacts"][f"{made}:{FILES[kind][0]}"]
    files["validation"] = pkg / "validation.json"
    shutil.copy2(state.version_dir / record["validation"]["report"], files["validation"])
    files["licences"] = pkg / "LICENSES.md"
    files["licences"].write_text(licences_md(record, main), encoding="utf-8")
    manifest = {"schema": "apollo.asset-manifest/1", "exported_at": now(), "engine": engine,
                "asset": {k: asset[k] for k in ("id", "name", "category", "brief", "tags")},
                "version": record["version"], "parent": record.get("parent"), "pipeline": record["pipeline"],
                "params": record["params"], "plan": record["plan"], "artifacts": record["artifacts"],
                "validation": record.get("validation"), "engine_validation": record.get("engine_validation"),
                "licence": main.get("licence"), "files": {k: p.name for k, p in files.items()}}
    files["manifest"] = pkg / f"{name}.asset-manifest.json"
    files["manifest"].write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    dest = state.library.asset_dir(record["asset_id"]) / "exports" / engine / record["version"]
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(pkg, dest / name)
    return StageOutput(files, kinds={**kinds, "manifest": "report.json", "licences": "text.markdown",
                                     "validation": "report.json"}, metadata={"export_dir": str(dest / name)})


def _source_params(prompt_help: str) -> list[ParamSpec]:
    drawn, brought = {"source": ["prompt"]}, {"source": ["import"]}
    return [
        ParamSpec("source", "Where the picture comes from", "choice", "prompt", ["prompt", "import"],
                  "prompt: drawn from your description · import: a picture you have"),
        ParamSpec("prompt", "What to draw", "textarea", None, show_when=drawn, help=prompt_help),
        ParamSpec("picture_model", "Picture model", "choice", "flux", ["flux", "qwen"], show_when=drawn,
                  help="FLUX.2 Klein, or Qwen-Image (approve its licence warning first)"),
        ParamSpec("seed", "Seed", "number", 1, show_when=drawn),
        ParamSpec("image", "Picture", "file", None, show_when=brought),
        ParamSpec("image_licence", "Picture's licence", "choice", "unknown", PICTURE_LICENCES, show_when=brought),
        ParamSpec("licence_note", "Licence note", "text", None, show_when=brought),
    ]


_ENGINE = ParamSpec("engine", "Engine", "choice", "godot", ["godot", "generic"],
                    help="godot: also a resource file, loaded in Godot to check it · generic: the pictures")


def _tileset_stages(p: dict) -> list[Stage]:
    imported = (p.get("source") or "prompt") == "import"
    size = ranged(p, "tile_size", 64, 8, 512)
    pixel = _choice(p, "style", ("smooth", "pixel"), "smooth") == "pixel"
    cell = ranged(p, "cell_size", size, 4, 2048) if imported else None
    join = _choice(p, "seamless", ("auto", "yes", "no"), "auto")
    # Fading edges would invent colours in pixel art, and a sheet's corners must stay corners.
    join_them = join == "yes" or (join == "auto" and not imported and not pixel)
    names = [t.strip() for t in str(p.get("prompt") or "").replace(";", "\n").splitlines() if t.strip()]
    if len(names) > 16:
        raise ValueError("draw at most 16 tiles at a time")
    frame = PIXEL_TILE_FRAME if pixel else TILE_FRAME
    stages, pictures = _pictures(p, names, frame)
    stages.append(Stage("tiles", capability="image.tiles", provider="2d", title="Make the tileset", marks="processed",
                        inputs={f"image_{n}": ref for n, ref in enumerate(pictures, 1)},
                        params={"tile_size": size, "cell_size": cell, "pixel": pixel, "seamless": join_them}))
    return stages + _tail(p, "tiles", check_tiles, {"resource": "tiles:resource", "atlas": "tiles:atlas"})


def _material_stages(p: dict) -> list[Stage]:
    size = ranged(p, "size", 1024, 64, 4096)
    join = _choice(p, "seamless", ("yes", "no"), "yes") == "yes"
    what = str(p.get("prompt") or p.get("brief") or "").strip()
    stages, pictures = _pictures(p, [what] if what else [], MATERIAL_FRAME)
    stages.append(Stage("maps", capability="image.material", provider="2d", title="Make the maps", marks="processed",
                        inputs={"image": pictures[0]},
                        params={"size": size, "seamless": join,
                                "normal_strength": _fraction(p, "normal_strength", 1.0, 10),
                                "roughness": _fraction(p, "roughness", 0.8),
                                "metallic": _fraction(p, "metallic", 0.0)}))
    return stages + _tail(p, "maps", check_maps, {
        "resource": "maps:resource", "albedo": "maps:albedo", "normal": "maps:normal", "roughness": "maps:roughness"})


TILESET_2D = Pipeline(
    id="tileset-2d", title="Tileset", category="sprite",
    description="Square tiles for a 2D map, from a sheet you have or drawn from a list: one atlas, seam checks, and "
                "a Godot TileSet. No autotile rules.",
    params=[*_source_params("one tile a line, e.g. grass / dry dirt / stone path (up to 16)"),
            ParamSpec("tile_size", "Tile size (px)", "number", 64),
            ParamSpec("cell_size", "Cell size in the sheet (px)", "number", None, show_when={"source": ["import"]},
                      help="how wide one tile is in your picture; empty means the tile size"),
            ParamSpec("style", "Art style", "choice", "smooth", ["smooth", "pixel"],
                      help="pixel: resized without smoothing"),
            ParamSpec("seamless", "Make tiles repeat", "choice", "auto", ["auto", "yes", "no"],
                      help="auto: drawn smooth tiles yes; your sheet and pixel art are left as they are"),
            _ENGINE],
    build=_tileset_stages, main_artifact="tiles:atlas")

TEXTURE_PBR = Pipeline(
    id="texture-pbr", title="Material", category="texture",
    description="A repeating surface material: the colour picture plus normal, height and roughness maps estimated "
                "from its brightness, and a Godot material.",
    params=[*_source_params("the surface, e.g. old oak planks"),
            ParamSpec("size", "Size (px)", "number", 1024, help="a power of two, such as 512 or 1024"),
            ParamSpec("seamless", "Make it repeat", "choice", "yes", ["yes", "no"],
                      help="no: the picture already repeats"),
            ParamSpec("normal_strength", "Bumpiness", "number", 1.0, help="0 to 10"),
            ParamSpec("roughness", "Roughness", "number", 0.8, help="0 shiny to 1 matte"),
            ParamSpec("metallic", "Metallic", "number", 0.0, help="0 for wood, stone or cloth; 1 for bare metal"),
            _ENGINE],
    build=_material_stages, main_artifact="maps:albedo")
