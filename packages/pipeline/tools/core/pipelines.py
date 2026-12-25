"""Pipeline definitions and the engine-internal stages they use. See docs/PIPELINES.md."""

from __future__ import annotations

import json
import random
import shutil
from pathlib import Path

from tools.core import engines, validation
from tools.core.pipeline import (AWAITING_APPROVAL, ParamSpec, Pipeline, RunState, Stage, StageFailed)
from tools.core.providers import StageContext, StageOutput
from tools.core.providers.blender import RECIPES
from tools.core.storage import now, read_json, slug

SOURCES = {
    # source choice -> (stage capability, default provider, artifact name of the mesh, input wiring)
    "procedural": ("mesh.generate.procedural", "blender-procedural"),
    "kiln": ("mesh.compile.from-text", "kiln3d"),
    "image": ("mesh.generate.from-image", "assetfurnace-pixal3d"),
    "import": ("source.import", "file-import"),
}


def _number(p: dict, name: str, default: float | None, whole: bool = False) -> float | None:
    """A parameter that has to be a number above zero, or empty for the default."""
    value = p.get(name)
    if value is None or value == "":
        return default
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be a number, not {value!r}") from None
    if not 0 < number < float("inf") or (whole and not number.is_integer()):
        raise ValueError(f"{name} must be a {'whole number' if whole else 'number'} above zero")
    return int(number) if whole else number


def _upright(p: dict, generated: bool) -> bool:
    """`auto` stands up what a model generated; a file the user made keeps its own angle."""
    choice = p.get("upright")
    if choice is None or choice == "" or choice == "auto":
        return generated
    if choice in (True, "yes"):
        return True
    if choice in (False, "no"):
        return False
    raise ValueError(f"upright must be auto, yes or no, not {choice!r}")


def _required(p: dict, name: str, what: str) -> str:
    value = str(p.get(name) or "").strip()
    if not value:
        raise ValueError(f"choose {what} ({name})")
    return value


# --- engine-internal stages ------------------------------------------------------------------------

def _validate_prop(state: RunState, ctx: StageContext) -> StageOutput:
    processing = None
    rep = ctx.inputs.get("processing")
    if rep and rep.exists():
        processing = read_json(rep)
    report = validation.validate_prop_3d(ctx.inputs["mesh"], ctx.params, processing)
    out = ctx.work_dir / "validation.json"
    data = validation.write(report, out)
    state.record["validation"] = {"profile": data["profile"], "passed": data["passed"], "counts": data["counts"],
                                  "report": out.relative_to(state.version_dir).as_posix()}
    if not report.passed:
        failed = [f"{c.label} ({c.measured} vs {c.expected})" for c in report.checks if c.severity == "error" and c.status == "fail"]
        raise StageFailed("validation failed: " + "; ".join(failed))
    return StageOutput({"report": out}, kinds={"report": "report.json"}, metadata=data["counts"])


def _validate_character(state: RunState, ctx: StageContext) -> StageOutput:
    processing = None
    rep = ctx.inputs.get("processing")
    if rep and rep.exists():
        processing = read_json(rep)
    report = validation.validate_character_3d(ctx.inputs["mesh"], ctx.params, processing)
    out = ctx.work_dir / "validation.json"
    data = validation.write(report, out)
    state.record["validation"] = {"profile": data["profile"], "passed": data["passed"], "counts": data["counts"],
                                  "report": out.relative_to(state.version_dir).as_posix()}
    if not report.passed:
        failed = [f"{c.label} ({c.measured} vs {c.expected})" for c in report.checks if c.severity == "error" and c.status == "fail"]
        raise StageFailed("validation failed: " + "; ".join(failed))
    return StageOutput({"report": out}, kinds={"report": "report.json"}, metadata=data["counts"])


def _engine_report_path(ctx: StageContext) -> Path:
    """The engine importer's report, whatever input key the stage wired it under.

    The engine tail stages wire it under ``"engine"``; hand-built stages in
    tests may use ``"godot"`` or ``"unreal"``. Accept all of them.
    """
    return ctx.inputs.get("engine") or ctx.inputs.get("godot") or ctx.inputs.get("unreal") or ctx.inputs.get("unity")


def _godot_verdict(state: RunState, ctx: StageContext) -> StageOutput:
    raw = read_json(_engine_report_path(ctx))
    from tools.core import glb
    height = (glb.read(ctx.inputs["mesh"]).size or [0, 0, 0])[1]
    report = validation.validate_godot_import(raw, height)
    out = ctx.work_dir / "engine-validation.json"
    data = validation.write(report, out)
    state.record["engine_validation"] = {"engine": "godot", "passed": data["passed"], "counts": data["counts"],
                                         "report": out.relative_to(state.version_dir).as_posix()}
    if not report.passed:
        raise StageFailed("Godot check failed: " + "; ".join(c.label for c in report.checks if c.severity == "error" and c.status == "fail"))
    return StageOutput({"report": out}, kinds={"report": "report.json"}, metadata=data["counts"])


def _unreal_verdict(state: RunState, ctx: StageContext) -> StageOutput:
    raw = read_json(_engine_report_path(ctx))
    report = validation.validate_unreal_import(raw)
    out = ctx.work_dir / "engine-validation.json"
    data = validation.write(report, out)
    state.record["engine_validation"] = {"engine": "unreal", "passed": data["passed"], "counts": data["counts"],
                                         "report": out.relative_to(state.version_dir).as_posix()}
    if not report.passed:
        raise StageFailed("Unreal check failed: " + "; ".join(c.label for c in report.checks if c.severity == "error" and c.status == "fail"))
    return StageOutput({"report": out}, kinds={"report": "report.json"}, metadata=data["counts"])


def _unity_verdict(state: RunState, ctx: StageContext) -> StageOutput:
    raw = read_json(_engine_report_path(ctx))
    report = validation.validate_unity_import(raw)
    out = ctx.work_dir / "engine-validation.json"
    data = validation.write(report, out)
    state.record["engine_validation"] = {"engine": "unity", "passed": data["passed"], "counts": data["counts"],
                                         "report": out.relative_to(state.version_dir).as_posix()}
    if not report.passed:
        raise StageFailed("Unity check failed: " + "; ".join(c.label for c in report.checks if c.severity == "error" and c.status == "fail"))
    return StageOutput({"report": out}, kinds={"report": "report.json"}, metadata=data["counts"])


def _licences_md(record: dict, main: dict) -> str:
    lic = main.get("licence") or {}
    lines = [f"# Licences: {record['asset_id']} {record['version']}", "",
             f"Overall classification: **{lic.get('classification', 'unknown')}**", "",
             "This file records what Apollo knows. It is not legal advice; unknown means nobody has checked.", ""]
    if lic.get("conditions"):
        lines += ["## Conditions", ""] + [f"- {c}" for c in lic["conditions"]] + [""]
    lines += ["## Components", "", "| Component | Classification | Code | Weights | Output terms | Source | Verified |",
              "|---|---|---|---|---|---|---|"]
    for c in lic.get("components", []):
        lines.append(f"| {c['component']} | {c['classification']} | {c.get('code_licence') or ''} | {c.get('weights_licence') or ''} "
                     f"| {c.get('output_terms') or ''} | {c.get('source_url') or ''} | {c.get('verified_on') or 'no'} |")
    return "\n".join(lines) + "\n"


def _package(state: RunState, ctx: StageContext) -> StageOutput:
    record = state.record
    asset = state.library.get(record["asset_id"])
    engine = record["params"].get("engine") or asset.get("engine", "godot")
    main_ref = ctx.params["main"]
    main = record["artifacts"][main_ref]
    name = slug(asset["name"])
    pkg = ctx.work_dir / name
    pkg.mkdir(parents=True)
    glb_path = pkg / f"{name}.glb"
    shutil.copy2(state.version_dir / main["path"], glb_path)
    files = {"mesh": glb_path}
    for key, fname in (("validation", "validation.json"), ("engine_validation", "engine-validation.json")):
        if record.get(key):
            shutil.copy2(state.version_dir / record[key]["report"], pkg / fname)
            files[key] = pkg / fname
    (pkg / "LICENSES.md").write_text(_licences_md(record, main))
    files["licences"] = pkg / "LICENSES.md"
    manifest = {"schema": "apollo.asset-manifest/1", "exported_at": now(), "engine": engine,
                "asset": {k: asset[k] for k in ("id", "name", "category", "brief", "tags")},
                "version": record["version"], "parent": record.get("parent"), "pipeline": record["pipeline"],
                "params": record["params"], "plan": record["plan"],
                "stages": {k: {kk: v.get(kk) for kk in ("status", "provider", "seconds", "attempts")} for k, v in record["stages"].items()},
                "artifacts": record["artifacts"], "validation": record.get("validation"),
                "engine_validation": record.get("engine_validation"), "licence": main.get("licence"),
                "files": {k: p.name for k, p in files.items()}}
    mpath = pkg / f"{name}.asset-manifest.json"
    mpath.write_text(json.dumps(manifest, indent=2))
    files["manifest"] = mpath
    # The library copy of the export, beside the asset (not inside the game repo: that is `asset export --to`).
    dest = state.library.asset_dir(record["asset_id"]) / "exports" / engine / record["version"]
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(pkg, dest / name)
    return StageOutput(files, kinds={"mesh": "mesh.glb", "manifest": "report.json", "licences": "text.markdown",
                                     "validation": "report.json", "engine_validation": "report.json"},
                       metadata={"export_dir": str(dest / name)})


# --- prop-3d ---------------------------------------------------------------------------------------


def _prop3d_tail_stages(p: dict, mesh_name: str = "mesh", start_from: str = "source",
                        generated: bool = False) -> list[Stage]:
    """The shared prop-3d tail: inspect, process, validate, preview, engine check, package.

    The engine (Godot / Unreal / Generic) comes from the run params and selects
    the import check, verdict and package stage. `validate` waits for human
    approval of its report before the engine check; `package` waits for
    approval before the asset is exported.
    """
    height = _number(p, "target_height_m", None)
    budget = _number(p, "max_triangles", 20000, whole=True)
    engine = engines.get(p.get("engine") or "godot")
    stages: list[Stage] = [
        Stage("inspect-raw", capability="mesh.inspect", provider="gltf-inspect", title="Measure the raw mesh",
              inputs={"mesh": f"{start_from}:{mesh_name}"}, timeout_s=300),
        Stage("process", capability="mesh.process", provider="blender-process", title="Clean up for a game engine",
              inputs={"mesh": f"{start_from}:{mesh_name}"}, marks="processed", timeout_s=1800,
              params={"max_triangles": budget, "target_height_m": height, "join": True, "make_uvs": True, "upright": _upright(p, generated),
                      "max_texture_px": _number(p, "max_texture_px", 2048, whole=True)}),
        Stage("validate", builtin=_validate_prop, title="Validate (prop-3d profile)", marks="validated",
              inputs={"mesh": "process:mesh", "processing": "process:report"},
              params={"max_triangles": budget, "target_height_m": height, "max_texture_px": _number(p, "max_texture_px", 2048, whole=True)},
              approval="after"),
        Stage("preview", capability="render.preview.png", provider="blender-thumbnail", title="Preview thumbnail",
              inputs={"mesh": "process:mesh"}, params={"size": 512}, timeout_s=600, optional=True),
    ]
    stages += engines.engine_tail_stages(
        engine, p, "process:mesh",
        timeout_s=900 if engine.id in ("godot", "unreal", "unity") else None,
        engine_marks="engine-verified",
        approval_before_package=True,
    )
    return stages


def _prop3d_stages(p: dict) -> list[Stage]:
    source = p.get("source") or "procedural"
    if source not in SOURCES:
        raise ValueError(f"source must be one of {', '.join(SOURCES)}")
    cap, provider = SOURCES[source]
    height = _number(p, "target_height_m", None)
    name = slug(p.get("name") or "prop").replace("-", "_")
    seed = p.get("seed")
    if seed is None:
        seed = random.randrange(2 ** 31)
        p["seed"] = seed  # record so the run is reproducible via the manifest
    seed = int(seed)
    src_params: dict = {"seed": seed}
    src_inputs: dict = {}
    stages: list[Stage] = []
    if source == "procedural":
        src_params.update(recipe=p.get("recipe") or "crate", height_m=height or 1.0, name=name)
    elif source == "kiln":
        src_params.update(name=name, template=p.get("template") or "bean", style=p.get("style") or None)
        if p.get("kiln_source"):
            src_params["source"] = p["kiln_source"]
    elif source == "image":
        stages.append(Stage("reference", capability="source.import", provider="file-import", title="Reference picture",
                            params={"path": _required(p, "image", "a picture"), "licence": p.get("image_licence") or "unknown",
                                    "licence_note": p.get("image_licence_note") or ""}))
        src_inputs = {"image": "reference:source"}
    elif source == "import":
        src_params = {"path": _required(p, "path", "a GLB file"), "licence": p.get("licence") or "unknown", "licence_note": p.get("licence_note") or ""}
    mesh_name = "source" if source == "import" else "mesh"
    src_provider = p.get("provider.source") or provider
    stages += [
        Stage("source", capability=cap, provider=src_provider, title="Make the mesh", params=src_params,
              inputs=src_inputs, marks="generated"),
    ]
    stages += _prop3d_tail_stages(p, mesh_name=mesh_name, generated=source == "image")
    return stages


def _prop3d_from_brief_stages(p: dict) -> list[Stage]:
    """brief -> concept image (mflux FLUX.2 Klein) -> cutout (BiRefNet) -> prop-3d tail."""
    name = slug(p.get("name") or "prop").replace("-", "_")
    seed = p.get("seed")
    if seed is None:
        seed = random.randrange(2 ** 31)
        p["seed"] = seed
    seed = int(seed)
    width = _number(p, "image_width", 512, whole=True)
    height = _number(p, "image_height", 512, whole=True)
    steps = _number(p, "image_steps", 4, whole=True)
    stages: list[Stage] = [
        Stage("concept", capability="image.generate", provider="mflux-flux2", title="Concept image from brief",
              params={"prompt": p.get("brief") or name, "seed": seed, "width": width, "height": height, "steps": steps},
              marks="generated"),
        Stage("cutout", capability="image.remove-background", provider="birefnet", title="Remove the background",
              inputs={"image": "concept:image"}, marks="generated"),
        Stage("source", capability="mesh.generate.from-image", provider="assetfurnace-pixal3d",
              title="Make the mesh from the cutout", inputs={"image": "cutout:image"}, marks="generated",
              approval="after"),
    ]
    stages += _prop3d_tail_stages(p, mesh_name="mesh", generated=True)
    return stages


PROP_3D = Pipeline(
    id="prop-3d", title="3D prop", category="prop",
    description="A static prop for a game engine: make or bring a mesh, clean it up in Blender, validate it, "
                "check it imports in Godot, and package it with its manifest and licences.",
    params=[
        ParamSpec("source", "Where the mesh comes from", "choice", "procedural", list(SOURCES),
                  "procedural: Blender recipe · kiln: KILN text-to-3D compiler · image: Pixal3D from a picture · import: a GLB you have"),
        ParamSpec("recipe", "Recipe", "choice", "crate", list(RECIPES), show_when={"source": ["procedural"]}),
        ParamSpec("template", "KILN template", "text", "bean", help="a kiln-gen `new model --template` name",
                  show_when={"source": ["kiln"]}),
        ParamSpec("style", "KILN style", "text", None, show_when={"source": ["kiln"]}),
        ParamSpec("kiln_source", "KILN source (.kiln.yaml)", "textarea", None,
                  help="optional; its name: must match the asset name", show_when={"source": ["kiln"]}),
        ParamSpec("image", "Picture of the object", "file", None, help="PNG/JPEG, one object, plain background",
                  show_when={"source": ["image"]}),
        ParamSpec("image_licence", "Picture's licence", "choice", "unknown",
                  ["unknown", "not-applicable", "commercial-clear", "conditional", "non-commercial"],
                  show_when={"source": ["image"]}),
        ParamSpec("provider.source", "Image-to-3D provider", "choice", "assetfurnace-pixal3d",
                  ["assetfurnace-pixal3d", "meshy"],
                  help="Pixal3D runs locally via AssetFurnace; Meshy is a remote paid service that uploads your image",
                  show_when={"source": ["image"]}),
        ParamSpec("path", "GLB file", "file", None, show_when={"source": ["import"]}),
        ParamSpec("licence", "File's licence", "choice", "unknown",
                  ["unknown", "not-applicable", "commercial-clear", "conditional", "non-commercial"],
                  help="what you know about the file's rights; 'commercial-clear' is recorded as your declaration",
                  show_when={"source": ["import"]}),
        ParamSpec("licence_note", "Licence note", "text", None, show_when={"source": ["import"]}),
        ParamSpec("upright", "Stand it upright", "choice", "auto", ["auto", "yes", "no"],
                  help="auto: models made from a picture are straightened, your own files are not",
                  show_when={"source": ["image", "import"]}),
        ParamSpec("seed", "Seed", "number", 1),
        ParamSpec("target_height_m", "Height (m)", "number", 1.0, help="scaled to this; leave empty to keep"),
        ParamSpec("max_triangles", "Triangle budget", "number", 20000),
        ParamSpec("max_texture_px", "Max texture size (px)", "number", 2048),
    ],
    build=_prop3d_stages, main_artifact="process:mesh")

PROP_3D_FROM_BRIEF = Pipeline(
    id="prop-3d-from-brief", title="3D prop from brief", category="prop",
    description="A prop from nothing but a brief: generate a concept image with MFLUX FLUX.2 Klein, "
                "remove the background with BiRefNet, then build and package it through prop-3d.",
    params=[
        ParamSpec("seed", "Seed", "number", 1),
        ParamSpec("image_width", "Concept width (px)", "number", 512),
        ParamSpec("image_height", "Concept height (px)", "number", 512),
        ParamSpec("image_steps", "Concept steps", "number", 4),
        ParamSpec("image_licence", "Concept image's licence", "choice", "commercial-clear",
                  ["unknown", "not-applicable", "commercial-clear", "conditional", "non-commercial"]),
        ParamSpec("upright", "Stand it upright", "choice", "auto", ["auto", "yes", "no"],
                  help="auto: the generated model is straightened"),
        ParamSpec("target_height_m", "Height (m)", "number", 1.0, help="scaled to this; leave empty to keep"),
        ParamSpec("max_triangles", "Triangle budget", "number", 20000),
        ParamSpec("max_texture_px", "Max texture size (px)", "number", 2048),
    ],
    build=_prop3d_from_brief_stages, main_artifact="process:mesh")

def _character_3d_stages(p: dict) -> list[Stage]:
    """character-3d: import a mesh, process it skin-safe, rig with Blender Rigify, validate,
    engine-check, package."""
    height = _number(p, "target_height_m", None)
    budget = _number(p, "max_triangles", 20000, whole=True)
    stages: list[Stage] = [
        Stage("source", capability="source.import", provider="file-import", title="Import the mesh",
              params={"path": _required(p, "path", "a GLB file"), "licence": p.get("licence") or "unknown",
                      "licence_note": p.get("licence_note") or ""}, marks="generated"),
        Stage("inspect-raw", capability="mesh.inspect", provider="gltf-inspect", title="Measure the raw mesh",
              inputs={"mesh": "source:source"}, timeout_s=300),
        Stage("process", capability="mesh.process", provider="blender-process", title="Clean up for a game engine",
              inputs={"mesh": "source:source"}, marks="processed", timeout_s=1800,
              params={"max_triangles": budget, "target_height_m": height, "join": False, "make_uvs": True,
                      "max_texture_px": _number(p, "max_texture_px", 2048, whole=True)}),
        Stage("rig", capability="mesh.rig", provider="blender-rigify", title="Rig with Blender Rigify",
              inputs={"mesh": "process:mesh"}, marks="processed", timeout_s=1800,
              params={"target_height_m": height, "skin": True}),
        Stage("validate", builtin=_validate_character, title="Validate (character-3d profile)", marks="validated",
              inputs={"mesh": "rig:mesh", "processing": "rig:report"},
              params={"max_triangles": budget, "target_height_m": height, "max_texture_px": _number(p, "max_texture_px", 2048, whole=True)},
              approval="after"),
        Stage("preview", capability="render.preview.png", provider="blender-thumbnail", title="Preview thumbnail",
              inputs={"mesh": "rig:mesh"}, params={"size": 512}, timeout_s=600, optional=True),
    ]
    engine = engines.get(p.get("engine") or "godot")
    stages += engines.engine_tail_stages(
        engine, p, "rig:mesh",
        timeout_s=900 if engine.id in ("godot", "unreal", "unity") else None,
        engine_marks="engine-verified",
        approval_before_package=True,
    )
    return stages


CHARACTER_3D = Pipeline(
    id="character-3d", title="3D character", category="character",
    description="A rigged character for a game engine: import a mesh, clean it up in Blender (skin-safe), "
                "rig it with Blender Rigify, validate it, check it imports in Godot, and package it.",
    params=[
        ParamSpec("path", "GLB file", "file", None, help="A character mesh (GLB/GLTF), one character"),
        ParamSpec("licence", "File's licence", "choice", "unknown",
                  ["unknown", "not-applicable", "commercial-clear", "conditional", "non-commercial"],
                  help="what you know about the file's rights; 'commercial-clear' is recorded as your declaration"),
        ParamSpec("licence_note", "Licence note", "text", None),
        ParamSpec("seed", "Seed", "number", 1),
        ParamSpec("target_height_m", "Height (m)", "number", 1.8, help="scaled to this; leave empty to keep"),
        ParamSpec("max_triangles", "Triangle budget", "number", 20000),
        ParamSpec("max_texture_px", "Max texture size (px)", "number", 2048),
    ],
    build=_character_3d_stages, main_artifact="rig:mesh")

PIPELINES: dict[str, Pipeline] = {p.id: p for p in (PROP_3D, PROP_3D_FROM_BRIEF, CHARACTER_3D)}


def get(pipeline_id: str) -> Pipeline:
    try:
        return PIPELINES[pipeline_id]
    except KeyError:
        raise KeyError(f"no pipeline {pipeline_id!r}; known: {', '.join(PIPELINES)}") from None


__all__ = ["PIPELINES", "get", "StageFailed", "Path"]
