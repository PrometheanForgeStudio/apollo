"""Pipeline definitions and the engine-internal stages they use. See docs/PIPELINES.md."""

from __future__ import annotations

import json
import random
import re
import shutil
from dataclasses import replace
from pathlib import Path

from tools.core import engines, finishes, glb, joints, market, outputs, procs, quality, validation
from tools.core.pipeline import (AWAITING_APPROVAL, ParamSpec, Pipeline, RunState, Stage, StageFailed)
from tools.core.licensing import LicenceRecord
from tools.core.providers import StageContext, StageOutput
from tools.core.providers.birefnet import BirefNet
from tools.core.providers.importer import take_model
from tools.core.providers import kiln_rig
from tools.core.providers.blender import RECIPES, blender_exe
from tools.core.providers.pixal3d import Pixal3D
from tools.core.providers.pixel_match import PixelMatch
from tools.core.pixal3d_setup import MANIFEST, mv_models_dir
from tools.core.providers.spot_fix import parse_spots
from tools.core.storage import now, read_json, slug, write_json

SOURCES = {
    # source choice -> (stage capability, default provider, artifact name of the mesh, input wiring)
    "procedural": ("mesh.generate.procedural", "blender-procedural"),
    "kiln": ("mesh.compile.from-text", "kiln3d"),
    "image": ("mesh.generate.from-image", "pixal3d"),
    "import": ("source.import", "file-import"),
    "addon": ("mesh.generate.addon", "addon"),
}


# Parameters that order one change to one version, never inherited by the next.
ONE_OFF = ("fix_version", "spots", "skin_version", "skin", "skin_seed", "graft_version", "neck_cut", "parts_version", "parts")


# The pipelines that reduce a mesh to the budget, and so take it from the detail tier.
REDUCES = ("prop-3d", "prop-3d-from-brief", "prop-sheet-3d", "character-3d")
# Set beside a budget that came from the tier, so that a new version asks the tier again.
FROM_TIER = "budget_from_tier"


def run_params(pipeline_id: str, carried: dict, given: dict, asset: dict, same_build: bool = False) -> dict:
    """A run's parameters: an earlier version's `carried` over, what was `given` now, and the
    triangle budget of the asset's detail tier where nobody typed one."""
    # A spot fix, a skin or a moved joint keeps the mesh, so it keeps the budget it was built to.
    # `same_build` runs part of an earlier version again, so its one-off orders stay.
    params = {k: v for k, v in carried.items() if same_build or k not in ONE_OFF}
    reused = any({**params, **given}.get(k) if same_build else given.get(k)
                 for k in ("fix_version", "skin_version", "joint_version"))
    if not reused and params.pop(FROM_TIER, None):
        params.pop("max_triangles", None)
    params.update(given)
    if given.get("max_triangles"):
        params.pop(FROM_TIER, None)
    budget = quality.tier_budget(asset)
    if budget and pipeline_id in REDUCES and not reused and not params.get("max_triangles"):
        params.update({"max_triangles": str(budget), FROM_TIER: asset["tier"]})
    return params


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


def _levels(p: dict) -> int:
    """How many lighter copies to make: 0 (none, the default) to 3."""
    value = p.get("lods")
    if value is None or str(value) in ("", "0"):
        return 0
    if str(value) not in ("1", "2", "3"):
        raise ValueError(f"lods must be 0 to 3, not {value!r}")
    return int(value)


def _texture_format(p: dict) -> str:
    """`keep` leaves each texture as it came; `webp` re-encodes them all, much smaller."""
    value = p.get("texture_format") or "keep"
    if value not in ("keep", "webp"):
        raise ValueError(f"texture_format must be keep or webp, not {value!r}")
    return value


def _cleanup(p: dict) -> str:
    """How a mesh over its budget is brought down: see process_mesh.py."""
    value = p.get("cleanup") or "auto"
    if value not in ("auto", "rebuild", "quads", "decimate"):
        raise ValueError(f"cleanup must be auto, rebuild, quads or decimate, not {value!r}")
    return value


def _yes(p: dict, name: str, default: str) -> bool:
    value = p.get(name) or default
    if value not in ("yes", "no", True, False):
        raise ValueError(f"{name} must be yes or no, not {value!r}")
    return value in ("yes", True)


def _lod_params(p: dict, levels: int) -> dict:
    return {"levels": levels, "bake": _yes(p, "lod_bake", "yes"),
            "max_texture_px": _number(p, "max_texture_px", 2048, whole=True)}


def _web_stage(meshes: dict) -> Stage:
    return Stage("web", capability="mesh.compress", provider="gltfpack", title="Compressed copies for the web",
                 inputs=meshes, timeout_s=900)


def _web_copy(stages: list[Stage]) -> dict[str, str]:
    """What the package step takes of a character's web copy."""
    return {"web": "web:mesh"} if any(s.id == "web" for s in stages) else {}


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
    meant = state.library.defaults() | {k: v for k, v in state.library.get(state.record["asset_id"]).items() if v}
    if report.checks[0].status == "pass":
        quality.advise(report, glb.read(ctx.inputs["mesh"]), meant)
    out = ctx.work_dir / "validation.json"
    data = validation.write(report, out)
    state.record["validation"] = {"profile": data["profile"], "passed": data["passed"], "counts": data["counts"],
                                  "report": out.relative_to(state.version_dir).as_posix()}
    if not report.passed and not ctx.params.get("report_only"):
        failed = [f"{c.label} ({c.measured} vs {c.expected})" for c in report.checks if c.severity == "error" and c.status == "fail"]
        raise StageFailed("validation failed: " + "; ".join(failed))
    return StageOutput({"report": out}, kinds={"report": "report.json"}, metadata=data["counts"])


# Unity's Humanoid avatar maps bones by name (HumanBodyBones).
_UNITY_NAMES = {"Spine1": "Chest", "Spine2": "UpperChest"}   # "Spine" is already Unity's name
for _side in ("Left", "Right"):
    _UNITY_NAMES.update({f"{_side}UpLeg": f"{_side}UpperLeg", f"{_side}Leg": f"{_side}LowerLeg",
                         f"{_side}ToeBase": f"{_side}Toes", f"{_side}Arm": f"{_side}UpperArm",
                         f"{_side}ForeArm": f"{_side}LowerArm"})


def _unity_bone_names(state: RunState, ctx: StageContext) -> StageOutput:
    """Rename the joints only: animations and weights point at them by index."""
    out = ctx.work_dir / "character.glb"
    renamed = glb.rename_nodes(ctx.inputs["mesh"], out, _UNITY_NAMES)
    if not renamed:
        raise StageFailed("no bone had a name to change: is this the SkinTokens rig?")
    return StageOutput({"mesh": out}, kinds={"mesh": "mesh.glb"}, metadata={"renamed": renamed})


# How far to turn a model so the head it shows in its picture ends up pointing forward (+Z).
_FACING = {"front": 0, "left": 90, "right": -90, "back": 180}


def _face_front(state: RunState, ctx: StageContext) -> StageOutput:
    out = ctx.work_dir / "turned.glb"
    degrees = ctx.params["degrees"]
    # An animal drawn from the side rarely comes back dead straight, and the rigger needs it to.
    squared = glb.symmetry_yaw(ctx.inputs["mesh"], degrees) if ctx.params.get("square") else 0.0
    glb.turn(ctx.inputs["mesh"], out, degrees + squared)
    return StageOutput({"mesh": out}, kinds={"mesh": "mesh.glb"}, metadata={"turned_deg": degrees + squared})


def _validate_character(state: RunState, ctx: StageContext) -> StageOutput:
    processing = None
    rep = ctx.inputs.get("processing")
    if rep and rep.exists():
        processing = read_json(rep)
    report = validation.validate_character_3d(ctx.inputs["mesh"], ctx.params, processing)
    meant = state.library.defaults() | {k: v for k, v in state.library.get(state.record["asset_id"]).items() if v}
    if report.checks[0].status == "pass":
        quality.advise_target(report, glb.read(ctx.inputs["mesh"]), meant.get("target"))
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


def _stage_of(state: RunState, path: Path) -> str:
    """The stage that made the file connected to an input."""
    return next(a["stage"] for a in state.record["artifacts"].values() if state.version_dir / a["path"] == path)


def _take(state: RunState, ctx: StageContext, version: str, wanted: dict, needed: tuple):
    """Copies of an earlier version's artifacts, with their licence records. The stages that made
    them are remembered too: the disclosure has to name them, though none runs again here."""
    old = state.library.get_version(state.record["asset_id"], version)
    root = state.library.version_dir(state.record["asset_id"], version)
    files, kinds, licences = {}, {}, []
    for name, ref in wanted.items():
        art = old["artifacts"].get(ref)
        if not art:
            if name in needed:
                raise StageFailed(f"{version} has no {ref} to start from")
            continue
        files[name] = ctx.work_dir / f"{name}{Path(art['path']).suffix}"
        shutil.copy2(root / art["path"], files[name])
        kinds[name] = art["kind"]
        licences += [LicenceRecord.from_dict(c) for c in (art.get("licence") or {}).get("components", [])]
    models = {a.get("provider"): a.get("model") for a in old["artifacts"].values() if a.get("model")}
    state.record["reused_plan"] = old.get("reused_plan", []) + [
        {**row, "model": models.get(row.get("provider"))} for row in old.get("plan", []) if row.get("provider")]
    return old, files, kinds, licences


# What the source stage keeps so a model can take new skins.
_SKIN_SOURCE = {name: f"source:{name}" for name in ("shape", "shape_info", "input", "input_back")}


def _reuse_version(state: RunState, ctx: StageContext) -> StageOutput:
    """An earlier version's processed mesh, with what a repaint or a later skin needs."""
    version = ctx.params["version"]
    if any(r["id"] == "graft" for r in state.library.get_version(state.record["asset_id"], version).get("plan", [])):
        raise StageFailed(f"{version} has a hero face, which a spot fix would lose: fix the version without it")
    wanted = {"mesh": "process:mesh", "report": "process:report", "cameras": "source:cameras",
              "picture": "source:picture", "picture_back": "source:picture_back", **_SKIN_SOURCE}
    _, files, kinds, licences = _take(state, ctx, version, wanted, ("mesh", "report"))
    # The cameras and the pictures they name, in one file: a model not made from a picture has none.
    views: dict = {}
    if "cameras" in files and "picture" in files:
        views = {"transforms": read_json(files["cameras"]),
                 "pictures": [files[n].name for n in ("picture", "picture_back") if n in files]}
    files["views"] = ctx.work_dir / "views.json"
    files["views"].write_text(json.dumps(views), encoding="utf-8")
    kinds["views"] = "report.json"
    return StageOutput(files, kinds=kinds, licences=licences, metadata={"from_version": version})


# What a graft is made from, by the graft stage's input names: the stage and artifact that made it.
_GRAFT_INPUTS = {"body": "body-process:mesh", "rig": "body-rig:mesh", "cutout": "cutout:image",
                 "head": "head-process:mesh", "head_cutout": "head-cutout:image", "crop": "head-crop:report"}


def _graft_base(state: RunState, ctx: StageContext) -> StageOutput:
    """The body and head an earlier hero version built, to graft them again."""
    version = ctx.params["version"]
    old = state.library.get_version(state.record["asset_id"], version)
    if not any(r["id"] == "graft" for r in old.get("plan", [])):
        raise StageFailed(f"{version} has no hero face to graft again")
    # A version that was itself grafted again holds them under its own base stage.
    wanted = {name: f"base:{name}" if f"base:{name}" in old["artifacts"] else ref
              for name, ref in _GRAFT_INPUTS.items()}
    _, files, kinds, licences = _take(state, ctx, version, wanted, tuple(wanted))
    return StageOutput(files, kinds=kinds, licences=licences, metadata={"from_version": version})


def _neck_cut(p: dict) -> float | None:
    cut = _number(p, "neck_cut", None)
    if cut is not None and not 0 < cut < 100:
        raise ValueError(f"neck_cut is a percentage of the model's height, between 0 and 100, not {cut:g}")
    return cut


def _graft_stage(p: dict, inputs: dict) -> Stage:
    cut = _neck_cut(p)
    return Stage("graft", capability="mesh.graft-head", provider="head-graft", title="Put the new head on the body",
                 inputs=inputs, params={} if cut is None else {"neck_cut": cut}, marks="generated", timeout_s=900)


# --- skins: new paint on the same shape ------------------------------------------------------------

def _skin_base(state: RunState, ctx: StageContext) -> StageOutput:
    """The model to repaint: its finished mesh, processed mesh, saved shape and pictures."""
    version = ctx.params["version"]
    old = state.library.get_version(state.record["asset_id"], version)
    if any(r["id"] == "graft" for r in old.get("plan", [])):
        raise StageFailed(f"{version} has a hero face, which a skin cannot repaint yet: use the version without it")
    gate = next((r for r in old.get("plan", []) if r["id"] == "validate"), None)
    if gate is None:
        raise StageFailed(f"{version} is not a model a skin can start from")
    if not old["artifacts"].get("source:shape"):
        raise StageFailed(f"{version} kept no shape to repaint: it was made before skins, or without a saved "
                          "shape. Make it again from the same picture")
    wanted = {"mesh": "process:mesh", "report": "process:report", "final": gate["inputs"]["mesh"],
              "final_report": gate["inputs"]["processing"], **_SKIN_SOURCE}
    _, files, kinds, licences = _take(state, ctx, version, wanted, tuple(k for k in wanted if k != "input_back"))
    if read_json(files["shape_info"]).get("views") not in (1, 2):
        raise StageFailed("skins need a model made from one or two pictures, not four views")
    if ctx.params["back"] != ("input_back" in files):
        raise StageFailed("the back_view or back_image of this run does not match the model being repainted")
    return StageOutput(files, kinds=kinds, licences=licences, metadata={"from_version": version})


def _skin_rig(state: RunState, ctx: StageContext) -> StageOutput:
    """The new paint on the rigged model: mesh, weights and motions stay byte for byte."""
    out, report = ctx.work_dir / "character.glb", ctx.work_dir / "rig.json"
    glb.repaint(ctx.inputs["final"], out, {r: ctx.inputs[r] for r in ("colour", "orm") if r in ctx.inputs})
    shutil.copy2(ctx.inputs["report"], report)
    return StageOutput({"mesh": out, "report": report}, kinds={"mesh": "mesh.glb", "report": "report.json"})


def _skin_stages(p: dict, stages: list[Stage], character: bool) -> list[Stage]:
    """A skin of an earlier version: its pictures repainted (each approved), Pixal3D painting the saved
    shape from them, and that paint baked onto the old UVs. Nothing is meshed or rigged again."""
    version = str(p["skin_version"]).strip()
    words = str(p.get("skin") or "").strip()
    if not words:
        raise ValueError("say what to change (skin), for example \"make the skirt gold\"")
    if not BirefNet().detect().installed:
        raise ValueError("skins need BiRefNet, to check the new picture still lines up with the model")
    seed = p.get("skin_seed")
    if seed in (None, ""):
        seed = random.randrange(2 ** 31)
        p["skin_seed"] = seed
    back = _wants_back(p)
    plan: list[Stage] = [Stage("base", builtin=_skin_base, title=f"Take the model of {version}",
                               params={"version": version, "back": back}, marks="generated")]
    pictures, originals = {}, {}
    for n, (side, ref) in enumerate((("front", "base:input"), ("back", "base:input_back"))[:2 if back else 1]):
        plan += [Stage(f"skin-{side}", capability="image.recolour", provider=_painter(p),
                       title=f"Repaint the {side} picture", inputs={"image": ref}, marks="generated",
                       params={"instruction": words, "side": side, "seed": int(seed) + n}, timeout_s=1800,
                       approval="after"),
                 Stage(f"{side}-cutout", capability="image.remove-background", provider="birefnet",
                       title=f"Cut out the {side}", inputs={"image": f"skin-{side}:image"})]
        key = "image" if side == "front" else "back"
        pictures[key] = f"{side}-cutout:image"
        originals["original" if side == "front" else "original_back"] = ref
    plan.append(Stage("source", capability="mesh.repaint.shape", provider="pixal3d", title="Paint the saved shape",
                      inputs={**pictures, **originals, "shape": "base:shape", "shape_info": "base:shape_info"},
                      marks="generated"))
    paint = _pixel_match(p, "pixal3d", back)
    plan += paint
    plan.append(Stage("process", capability="mesh.bake-paint", provider="blender-repaint", title="Bake the new paint",
                      inputs={"mesh": "base:mesh", "report": "base:report",
                              "paint": f"{paint[-1].id if paint else 'source'}:mesh"},
                      marks="processed", timeout_s=1800))
    final = "process:mesh"
    if character:
        textures = {r: f"process:{r}" for r in ("colour", "orm")}
        plan.append(Stage("rig", builtin=_skin_rig, title="Put the paint on the rigged model", marks="processed",
                          inputs={"final": "base:final", "report": "base:final_report", **textures}))
        final = "rig:mesh"
    # From the validation on, the pipeline is the usual one, pointed at the skinned model.
    moved = {ref: final for ref in ("animate:mesh", "bone-names:mesh")}
    # A character's web copy is made just before it, of the model the package step also takes.
    for stage in stages[next(i for i, s in enumerate(stages) if s.id == "validate" or (character and s.id == "web")):]:
        plan.append(replace(stage, inputs={k: moved.get(v, v) for k, v in stage.inputs.items()},
                            params={k: moved.get(v, v) if isinstance(v, str) else v
                                    for k, v in stage.params.items()}))
    return plan


def _spot_fix_stages(p: dict, stages: list[Stage]) -> list[Stage]:
    """The same pipeline on an earlier version's mesh: everything up to processing is replaced by
    that mesh and the repairs, under the same stage ids so what follows is unchanged."""
    parse_spots(p.get("spots"))        # a bad mark fails before anything runs
    version = str(p.get("fix_version") or "").strip()
    after = stages[next(i for i, s in enumerate(stages) if s.id == "process") + 1:]
    return [Stage("source", builtin=_reuse_version, title=f"Take the mesh of {version}",
                  params={"version": version}, marks="generated"),
            Stage("process", capability="mesh.patch-spot", provider="spot-fix", title="Spot fix",
                       inputs={"mesh": "source:mesh", "report": "source:report", "views": "source:views"},
                       params={"spots": p["spots"]}, marks="processed", timeout_s=1800),
            *after]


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
    made = {state.version_dir / a["path"]: a for a in record["artifacts"].values()}
    wired = {port: made[path] for port, path in ctx.inputs.items()}
    for level in (1, 2, 3):
        lod = wired.get(f"lod{level}") or record["artifacts"].get(f"lods:lod{level}")
        if lod:
            files[f"lod{level}"] = pkg / f"{name}_LOD{level}.glb"
            shutil.copy2(state.version_dir / lod["path"], files[f"lod{level}"])
    web_kinds = {}
    web = [a for port, a in wired.items() if port.startswith("web")]
    for art in web or [a for a in record["artifacts"].values() if a["stage"] == "web"]:
        if art["kind"] == "mesh.glb":
            suffix = "" if art["name"] == "mesh" else art["name"].replace("lod", "_LOD")
            key = f"web_{art['name']}"
            files[key] = pkg / f"{name}{suffix}.web.glb"
            shutil.copy2(state.version_dir / art["path"], files[key])
            web_kinds[key] = "mesh.glb"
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
    return StageOutput(files, kinds={**web_kinds, "mesh": "mesh.glb", "lod1": "mesh.glb", "lod2": "mesh.glb", "lod3": "mesh.glb", "manifest": "report.json", "licences": "text.markdown",
                                     "validation": "report.json", "engine_validation": "report.json"},
                       metadata={"export_dir": str(dest / name)})


# --- prop-3d ---------------------------------------------------------------------------------------


def _brushes(p: dict) -> list[dict]:
    """The picture brush's work, in order: [{"on": "front"|"back", "mask": path, "text": what goes there}]."""
    items = p.get("brushes") or []
    try:
        if isinstance(items, str):      # the command line hands over a list already, a form hands over text
            items = json.loads(items.strip() or "[]")
        brushes = [{k: str(item[k]).strip() for k in ("on", "mask", "text")} for item in items]
    except (ValueError, TypeError, KeyError):
        raise ValueError('brushes must be a list of {"on", "mask", "text"}') from None
    if not all(b["on"] in ("front", "back") and b["mask"] and b["text"] for b in brushes):
        raise ValueError('each brush needs on (front or back), a mask and the text for what goes there')
    return brushes


def _brush_stages(p: dict, seed: int, on: str, picture: str) -> tuple[list[Stage], str]:
    """The brush strokes on one picture, and the artifact that is now that picture. The last one
    waits for approval, so the picture is looked at before a model is made from it."""
    stages: list[Stage] = []
    mine = [b for b in _brushes(p) if b["on"] == on]
    for n, brush in enumerate(mine, 1):
        stages.append(Stage(f"mask-{on}-{n}", capability="source.import", provider="file-import",
                            title=f"Brush stroke {n} ({on})",
                            params={"path": brush["mask"], "licence": "not-applicable", "licence_note": "brush mask", "made_in_apollo": True}))
        stages.append(Stage(f"brush-{on}-{n}", capability="image.brush", provider=_painter(p),
                            title=f"Brush the {on} picture", params={"seed": seed, "instruction": brush["text"]},
                            inputs={"image": picture, "mask": f"mask-{on}-{n}:source"}, marks="generated",
                            timeout_s=1800, approval="after" if n == len(mine) else None))
        picture = f"brush-{on}-{n}:image"
    return stages, picture


def _painter(p: dict, edit: bool = True) -> str:
    """The provider of the chosen picture model."""
    model = p.get("picture_model") or "flux"
    if model == "hf" and not edit:
        return "hf-flux"          # remote; redrawing views of it stays on this machine
    if model not in ("flux", "qwen", "hf"):
        raise ValueError(f"picture_model must be flux, qwen or hf, not {model!r}")
    if model == "qwen":
        return "qwen-views" if edit else "qwen-image"
    return "flux2-back-view" if edit else "mflux-flux2"


def _picture_note(p: dict) -> str:
    """The note on a given picture: the form's one note, or `image_licence_note` from the command line."""
    return p.get("image_licence_note") or p.get("licence_note") or ""


def _wants_back(p: dict) -> bool:
    """A back picture was given, or asked to be drawn."""
    choice = p.get("back_view") or "none"
    if choice not in ("none", "draw"):
        raise ValueError(f"back_view must be none or draw, not {choice!r}")
    return choice == "draw" or bool(str(p.get("back_image") or "").strip())


def _back_stages(p: dict, seed: int, front: str) -> list[Stage]:
    """The back picture, cut out: the user's own, or one drawn from the front (`front` artifact)."""
    given = str(p.get("back_image") or "").strip()
    if given:
        first = Stage("back", capability="source.import", provider="file-import", title="Back picture",
                      params={"path": given, "licence": p.get("image_licence") or "unknown",
                              "licence_note": _picture_note(p)})
        picture = "back:source"
    else:
        first = Stage("back", capability="image.draw-back", provider=_painter(p), title="Draw the back",
                      params={"seed": seed}, inputs={"image": front}, marks="generated", timeout_s=1800)
        picture = "back:image"
    brushed, picture = _brush_stages(p, seed, "back", picture)
    return [first, *brushed, Stage("back-cutout", capability="image.remove-background", provider="birefnet",
                                   title="Cut out the back", inputs={"image": picture})]


def _wants_sides(p: dict) -> bool:
    """A side picture was given, or asked to be drawn."""
    choice = p.get("side_view") or "none"
    if choice not in ("none", "draw"):
        raise ValueError(f"side_view must be none or draw, not {choice!r}")
    right, left = (str(p.get(n) or "").strip() for n in ("right_image", "left_image"))
    if left and not right:
        raise ValueError("a left side picture goes with a right one (right_image)")
    wanted = choice == "draw" or bool(right)
    if wanted and not _wants_back(p):
        raise ValueError("side views go with a back view: set back_view=draw or give back_image")
    return wanted


def _side_stages(p: dict, seed: int, front: str) -> tuple[list[Stage], dict]:
    """The side pictures, cut out, and how they are wired into the source stage. Without a left
    picture the engine's left view is the right one mirrored."""
    licence = {"licence": p.get("image_licence") or "unknown", "licence_note": _picture_note(p)}
    stages: list[Stage] = []
    inputs: dict = {}
    for side, name in (("right", "right_image"), ("left", "left_image")):
        given = str(p.get(name) or "").strip()
        if given:
            stages.append(Stage(side, capability="source.import", provider="file-import",
                                title=f"{side.title()} side picture", params={"path": given, **licence}))
            picture = f"{side}:source"
        elif side == "right":
            stages.append(Stage(side, capability="image.draw-side", provider=_painter(p),
                                title="Draw the side", params={"seed": seed}, inputs={"image": front},
                                marks="generated", timeout_s=1800))
            picture = f"{side}:image"
        else:
            continue
        stages.append(Stage(f"{side}-cutout", capability="image.remove-background", provider="birefnet",
                            title=f"Cut out the {side} side", inputs={"image": picture}))
        inputs[side] = f"{side}-cutout:image"
    return stages, inputs


def _pixel_match(p: dict, provider: str, back: bool = False) -> list[Stage]:
    """The picture's own pixels on the model, when it was made here and the venv can paint."""
    choice = p.get("pixel_match") or "yes"
    if choice not in ("yes", "no"):
        raise ValueError(f"pixel_match must be yes or no, not {choice!r}")
    if choice == "no" or provider != "pixal3d" or not PixelMatch().detect().installed:
        return []
    return [Stage("pixel-match", capability="mesh.paint-from-photo", provider="pixel-match",
                  title="Paint from the picture", timeout_s=1800, marks="generated",
                  inputs={"mesh": "source:raw", "cameras": "source:cameras", "picture": "source:picture",
                          **({"picture_back": "source:picture_back"} if back else {})})]


def _made_from_picture(p: dict) -> tuple[list[Stage], str]:
    """The stages up to a fresh mesh from a picture, and the "<stage>:<artifact>" of that mesh."""
    stages = _prop3d_stages({**p, "source": "image"})
    last = max(i for i, s in enumerate(stages) if s.id in ("source", "pixel-match"))
    return stages[:last + 1], f"{stages[last].id}:mesh"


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
              params={"cleanup": _cleanup(p), "max_triangles": budget, "target_height_m": height, "join": True, "make_uvs": True, "upright": _upright(p, generated),
                      "texture_format": _texture_format(p),
                      "max_texture_px": _number(p, "max_texture_px", 2048, whole=True)}),
        Stage("validate", builtin=_validate_prop, title="Validate (prop-3d profile)", marks="validated",
              inputs={"mesh": "process:mesh", "processing": "process:report"},
              params={"max_triangles": budget, "target_height_m": height, "max_texture_px": _number(p, "max_texture_px", 2048, whole=True)},
              approval="after"),
        Stage("preview", capability="render.preview.png", provider="blender-thumbnail", title="Preview thumbnail",
              inputs={"mesh": "process:mesh"}, params={"size": 512}, timeout_s=600, optional=True),
    ]
    lods = _levels(p)
    packed = {f"lod{n}": f"lods:lod{n}" for n in range(1, lods + 1)}
    if _yes(p, "web_copy", "no"):
        packed |= {"web": "web:mesh", **{f"web_lod{n}": f"web:lod{n}" for n in range(1, lods + 1)}}
    if lods:
        stages.append(Stage("lods", capability="mesh.lod", provider="blender-lod", title="Levels of detail",
                            inputs={"mesh": "process:mesh"}, params=_lod_params(p, lods), timeout_s=1800))
    if _yes(p, "web_copy", "no"):
        stages.append(_web_stage({"mesh": "process:mesh",
                                  **{f"lod{n}": f"lods:lod{n}" for n in range(1, lods + 1)}}))
    stages += engines.engine_tail_stages(
        engine, p, "process:mesh",
        timeout_s=900 if engine.id in ("godot", "unreal", "unity") else None,
        engine_marks="engine-verified",
        approval_before_package=True,
        extras=packed,
    )
    return stages


def _prop3d_stages(p: dict) -> list[Stage]:
    if p.get("fix_version"):
        return _spot_fix_stages(p, _prop3d_stages({**p, "fix_version": None, "skin_version": None,
                                                   "source": "import", "path": "-"}))
    if p.get("skin_version"):
        return _skin_stages(p, _prop3d_stages({**p, "skin_version": None, "source": "import", "path": "-"}), False)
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
                                    "licence_note": _picture_note(p)}))
        brushed, front_picture = _brush_stages(p, seed, "front", "reference:source")
        stages += brushed
        src_inputs = {"image": front_picture}
        # Cut the subject out here when BiRefNet is set up; otherwise the 3D provider does it.
        # Hunyuan3D and Stable Fast 3D cannot, so for them the stage is always planned and a missing
        # BiRefNet stops the plan. So does asking to see the cut-out, which needs the stage.
        look = _yes(p, "approve_cutout", "no")
        if (look or BirefNet().detect().installed or p.get("provider.source") in ("hunyuan3d", "sf3d")
                or p.get("hero_face") == "yes"):
            stages.append(Stage("cutout", capability="image.remove-background", provider="birefnet",
                                title="Remove the background", inputs={"image": front_picture},
                                approval="after" if look else None))
            src_inputs = {"image": "cutout:image"}
    elif source == "addon":
        src_params.update(addon=_required(p, "addon", "an installed add-on's id"),
                          tool=_required(p, "addon_tool", "one of its tools"), inputs=p.get("addon_inputs") or "")
    elif source == "import":
        src_params = {"path": _required(p, "path", "a model file"), "licence": p.get("licence") or "unknown", "licence_note": p.get("licence_note") or ""}
    mesh_name = "source" if source == "import" else "mesh"
    src_provider = p.get("provider.source") or provider
    back = source == "image" and _wants_back(p)
    if source == "image" and not back and any(b["on"] == "back" for b in _brushes(p)):
        raise ValueError("there is no back picture to brush: set back_view=draw or give back_image")
    sides = source == "image" and _wants_sides(p)
    if back:
        if src_provider != "pixal3d":
            raise ValueError("a back picture needs Pixal3D (provider.source=pixal3d)")
        cap = "mesh.generate.from-views"
        front = src_inputs["image"]
        stages += _back_stages(p, seed, front)
        src_inputs = {**src_inputs, "back": "back-cutout:image"}
        if sides:
            more, wired = _side_stages(p, seed, front)
            stages += more
            src_inputs.update(wired)
    stages += [
        Stage("source", capability=cap, provider=src_provider, title="Make the mesh", params=src_params,
              inputs=src_inputs, marks="generated"),
    ]
    start = "source"
    if source == "image":
        paint = _pixel_match(p, src_provider, back)
        stages += paint
        start = "pixel-match" if paint else start
    stages += _prop3d_tail_stages(p, mesh_name=mesh_name, start_from=start, generated=source == "image")
    return stages


def _prop3d_from_brief_stages(p: dict) -> list[Stage]:
    """brief -> concept image -> cutout -> front, back and side views -> mesh -> prop-3d tail.

    The concept may show the subject from any angle, so it never shapes a mesh of several views: a
    straight front view is drawn from it, and the other views from that front.

    A person approves the concept, then the views, before the mesh is made from them. hf-trellis
    takes one picture, so it has no views and only the concept is approved."""
    name = slug(p.get("name") or "prop").replace("-", "_")
    seed = p.get("seed")
    if seed is None:
        seed = random.randrange(2 ** 31)
        p["seed"] = seed
    seed = int(seed)
    qwen = _painter(p, False) == "qwen-image"
    width = _number(p, "image_width", 768 if qwen else 512, whole=True)
    height = _number(p, "image_height", 768 if qwen else 512, whole=True)
    steps = _number(p, "image_steps", 8 if qwen else 4, whole=True)
    views = p.get("views") or "draw"
    if views not in ("draw", "none"):
        raise ValueError(f"views must be draw or none, not {views!r}")
    provider = p.get("provider.source") or "pixal3d"
    views = views if provider == "pixal3d" else "none"
    if views == "draw" and Pixal3D().detect().installed and not (mv_models_dir() / MANIFEST).is_file():
        raise ValueError("drawing the back and sides needs Pixal3D's front + back weights: run "
                         "python -m tools.core.pixal3d_setup --multiview, or set views=none")
    # Recorded, so a later skin or fix of this version knows which pictures made it.
    p["back_view"] = p["side_view"] = views
    stages: list[Stage] = [
        Stage("concept", capability="image.generate", provider=_painter(p, False), title="Concept image from brief",
              params={"prompt": p.get("brief") or name, "seed": seed, "width": width, "height": height, "steps": steps},
              marks="generated", approval="after", timeout_s=1800),
        Stage("cutout", capability="image.remove-background", provider="birefnet", title="Remove the background",
              inputs={"image": "concept:image"}),
    ]
    pictures = {"image": "cutout:image"}
    back = views == "draw"
    if back:
        stages += [
            Stage("front", capability="image.draw-front", provider=_painter(p), title="Draw the front",
                  params={"seed": seed}, inputs={"image": "cutout:image"}, marks="generated", timeout_s=1800),
            Stage("front-cutout", capability="image.remove-background", provider="birefnet",
                  title="Cut out the front", inputs={"image": "front:image"}),
        ]
        sides, wired = _side_stages(p, seed, "front-cutout:image")
        stages += _back_stages(p, seed, "front-cutout:image") + sides
        pictures |= {"image": "front-cutout:image", "back": "back-cutout:image", **wired}
    stages.append(Stage("source", capability="mesh.generate.from-views" if back else "mesh.generate.from-image",
                        provider="pixal3d", title="Make the mesh", inputs=pictures, marks="generated",
                        approval="before" if back else None))
    paint = _pixel_match(p, provider, back)
    stages += paint
    stages += _prop3d_tail_stages(p, mesh_name="mesh", start_from="pixel-match" if paint else "source", generated=True)
    return stages


PROP_3D = Pipeline(
    id="prop-3d", title="3D prop", category="prop",
    description="A static prop for a game engine: make or bring a mesh, clean it up in Blender, validate it, "
                "check it imports in Godot, and package it with its manifest and licences.",
    params=[
        ParamSpec("source", "Where the mesh comes from", "choice", "procedural", list(SOURCES),
                  "procedural: Blender recipe · kiln: KILN text-to-3D compiler · image: Pixal3D from a picture · import: a GLB you have · addon: an installed add-on makes it"),
        ParamSpec("recipe", "Recipe", "choice", "crate", list(RECIPES), show_when={"source": ["procedural"]}),
        ParamSpec("template", "KILN template", "text", "bean", help="a kiln-gen `new model --template` name",
                  show_when={"source": ["kiln"]}),
        ParamSpec("style", "KILN style", "text", None, show_when={"source": ["kiln"]}),
        ParamSpec("kiln_source", "KILN source (.kiln.yaml)", "textarea", None,
                  help="optional; its name: must match the asset name", show_when={"source": ["kiln"]}),
        ParamSpec("image", "Picture of the object", "file", None, help="PNG/JPEG, one object, plain background",
                  show_when={"source": ["image"]}),
        ParamSpec("picture_model", "Picture model", "choice", "flux", ["flux", "qwen"],
                  help="draws the pictures: FLUX.2 Klein, or Qwen-Image (approve its licence warning first)"),
        ParamSpec("back_view", "Back of the subject", "choice", "none", ["none", "draw"],
                  help="draw: the back is drawn from the front picture and both shape the model",
                  show_when={"source": ["image"]}),
        ParamSpec("back_image", "Picture from behind", "file", None,
                  help="your own back view: same pose, size and framing; used instead of drawing one",
                  show_when={"source": ["image"]}),
        ParamSpec("side_view", "Sides of the subject", "choice", "none", ["none", "draw"],
                  help="draw: the right side is drawn and mirrored for the left; needs a back view",
                  show_when={"source": ["image"]}),
        ParamSpec("right_image", "Picture of its right side", "file", None,
                  help="seen from its right, its front pointing to the picture's right edge",
                  show_when={"source": ["image"]}),
        ParamSpec("left_image", "Picture of its left side", "file", None,
                  help="optional; without it the right side is mirrored", show_when={"source": ["image"]}),
        ParamSpec("approve_cutout", "Check the cut-out first", "choice", "no", ["no", "yes"],
                  help="yes: wait for your approval of the background removal before the mesh is made (needs BiRefNet)",
                  show_when={"source": ["image"]}),
        ParamSpec("pixel_match", "Paint from the picture", "choice", "yes", ["yes", "no"],
                  help="copy the picture's own pixels onto the parts it can see", show_when={"source": ["image"]}),
        ParamSpec("image_licence", "Picture's licence", "choice", "unknown",
                  ["unknown", "not-applicable", "commercial-clear", "conditional", "non-commercial"],
                  show_when={"source": ["image"]}),
        ParamSpec("provider.source", "Image-to-3D provider", "choice", "pixal3d",
                  ["pixal3d", "trellis-cpp", "hunyuan3d", "sf3d", "meshy", "hf-trellis"],
                  help="Pixal3D and trellis-cpp (TRELLIS.2) run on this machine; hunyuan3d (not for the EU, UK or South Korea) and sf3d (free under US$1M revenue) are off until you agree to their licences; Meshy (paid) and hf-trellis (TRELLIS on a public Hugging Face Space) are remote and upload your image",
                  show_when={"source": ["image"]}),
        ParamSpec("addon", "Add-on", "text", None, help="the id of an installed add-on (Models & tools)",
                  show_when={"source": ["addon"]}),
        ParamSpec("addon_tool", "Its tool", "text", None, show_when={"source": ["addon"]}),
        ParamSpec("addon_inputs", "Tool inputs", "textarea", None, help="one name=value per line",
                  show_when={"source": ["addon"]}),
        ParamSpec("path", "Model file", "file", None, show_when={"source": ["import"]}),
        ParamSpec("licence", "File's licence", "choice", "unknown",
                  ["unknown", "not-applicable", "commercial-clear", "conditional", "non-commercial"],
                  help="what you know about the file's rights; recorded as your declaration, not as verified",
                  show_when={"source": ["import"]}),
        ParamSpec("licence_note", "Licence note", "text", None, show_when={"source": ["image", "import"]}),
        ParamSpec("upright", "Stand it upright", "choice", "auto", ["auto", "yes", "no"],
                  help="auto: models made from a picture are straightened, your own files are not",
                  show_when={"source": ["image", "import"]}),
        ParamSpec("seed", "Seed", "number", 1),
        ParamSpec("target_height_m", "Height (m)", "number", 1.0, help="scaled to this; leave empty to keep"),
        ParamSpec("max_triangles", "Triangle budget", "number", None,
                  help="empty: the most for the asset's detail tier, else 20,000"),
        ParamSpec("cleanup", "Reduce by", "choice", "auto", ["auto", "rebuild", "quads", "decimate"],
                  help="auto: rebuild only a heavy, broken mesh · rebuild: a new sealed surface with baked "
                       "textures · quads: the same with quad topology · decimate: collapse edges only"),
        ParamSpec("web_copy", "Compressed web copy", "choice", "no", ["no", "yes"],
                  help="also write .web.glb files with gltfpack (meshopt; needs a loader that reads it)"),
        ParamSpec("texture_format", "Texture format", "choice", "keep", ["keep", "webp"],
                  help="webp: smaller files; Godot reads it, check other engines"),
        ParamSpec("max_texture_px", "Max texture size (px)", "number", 2048),
        ParamSpec("lod_bake", "Bake detail into lower levels", "choice", "yes", ["yes", "no"],
                  help="give each level its own textures and a normal map, so it keeps the relief it lost"),
        ParamSpec("lods", "Levels of detail", "choice", "0", ["0", "1", "2", "3"],
                  help="lighter copies with 1/2, 1/4 and 1/8 of the triangles, packaged beside the model"),
        ParamSpec("skin_version", "New skin for version", "text", None,
                  help="e.g. v0001: new paint on that version's shape, so its rig and motions still fit"),
        ParamSpec("skin", "What to change", "text", None, help="e.g. make the skirt gold"),
        ParamSpec("skin_seed", "Skin seed", "number", None, help="another number draws the new picture again"),
        ParamSpec("fix_version", "Fix spots on version", "text", None,
                  help="e.g. v0001: reuse that version's mesh and repair the marked spots"),
        ParamSpec("spots", "Spots", "textarea", None,
                  help="mode,x,y,z,size; … with mode fill, smooth or repaint"),
        ParamSpec("brushes", "Picture brush", "textarea", None,
                  help='[{"on": "front" or "back", "mask": a PNG, white where painted, "text": what goes there}]',
                  show_when={"source": ["image"]}),
    ],
    build=_prop3d_stages, main_artifact="process:mesh")

PROP_3D_FROM_BRIEF = Pipeline(
    id="prop-3d-from-brief", title="3D prop from brief", category="prop",
    description="A prop from nothing but a brief: generate a concept image with MFLUX FLUX.2 Klein, "
                "remove the background with BiRefNet, then build and package it through prop-3d.",
    params=[
        ParamSpec("picture_model", "Picture model", "choice", "flux", ["flux", "qwen", "hf"],
                  help="draws the pictures: FLUX.2 Klein, or Qwen-Image (approve its licence warning first), "
                       "or hf: FLUX.1-schnell on a public Hugging Face Space, which is sent your brief"),
        ParamSpec("seed", "Seed", "number", 1),
        ParamSpec("image_width", "Concept width (px)", "number", 512),
        ParamSpec("image_height", "Concept height (px)", "number", 512),
        ParamSpec("provider.source", "Image-to-3D provider", "choice", "pixal3d", ["pixal3d", "hf-trellis"],
                  help="Pixal3D runs on this machine; hf-trellis is TRELLIS on a public Hugging Face Space, "
                       "which is sent the picture"),
        ParamSpec("views", "Back and sides", "choice", "draw", ["draw", "none"],
                  help="draw: the front is drawn from the concept, then the back and right side from the front "
                       "(left mirrors right), you approve them, and they shape the mesh (Pixal3D only; skins cannot repaint such a model) · "
                       "none: the mesh is made from the concept alone"),
        ParamSpec("image_steps", "Concept steps", "number", None, help="empty: 4 for FLUX, 8 for Qwen-Image"),
        ParamSpec("upright", "Stand it upright", "choice", "auto", ["auto", "yes", "no"],
                  help="auto: the generated model is straightened"),
        ParamSpec("target_height_m", "Height (m)", "number", 1.0, help="scaled to this; leave empty to keep"),
        ParamSpec("max_triangles", "Triangle budget", "number", None,
                  help="empty: the most for the asset's detail tier, else 20,000"),
        ParamSpec("cleanup", "Reduce by", "choice", "auto", ["auto", "rebuild", "quads", "decimate"],
                  help="auto: rebuild only a heavy, broken mesh · rebuild: a new sealed surface with baked "
                       "textures · quads: the same with quad topology · decimate: collapse edges only"),
        ParamSpec("web_copy", "Compressed web copy", "choice", "no", ["no", "yes"],
                  help="also write .web.glb files with gltfpack (meshopt; needs a loader that reads it)"),
        ParamSpec("texture_format", "Texture format", "choice", "keep", ["keep", "webp"],
                  help="webp: smaller files; Godot reads it, check other engines"),
        ParamSpec("max_texture_px", "Max texture size (px)", "number", 2048),
        ParamSpec("lod_bake", "Bake detail into lower levels", "choice", "yes", ["yes", "no"],
                  help="give each level its own textures and a normal map, so it keeps the relief it lost"),
        ParamSpec("lods", "Levels of detail", "choice", "0", ["0", "1", "2", "3"],
                  help="lighter copies with 1/2, 1/4 and 1/8 of the triangles, packaged beside the model"),
    ],
    build=_prop3d_from_brief_stages, main_artifact="process:mesh")

# --- joint corrections: the rig moved where it belongs ---------------------------------------------


def _joint_base(state: RunState, ctx: StageContext) -> StageOutput:
    """The rigged model an earlier version made, before its motions."""
    version = ctx.params["version"]
    wanted = {"mesh": "rig:mesh", "report": "rig:report"}
    _, files, kinds, licences = _take(state, ctx, version, wanted, tuple(wanted))
    return StageOutput(files, kinds=kinds, licences=licences, metadata={"from_version": version})


def _move_joints(state: RunState, ctx: StageContext) -> StageOutput:
    out, report = ctx.work_dir / "character.glb", ctx.work_dir / "rig.json"
    moves = joints.parse(ctx.params["joints"])
    joints.move(ctx.inputs["mesh"], out, moves)
    data = read_json(ctx.inputs["report"])
    data["moved_joints"] = {**data.get("moved_joints", {}), **{k: list(v) for k, v in moves.items()}}
    report.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return StageOutput({"mesh": out, "report": report}, kinds={"mesh": "mesh.glb", "report": "report.json"},
                       metadata={"moved": sorted(moves)})


def _joint_stages(p: dict) -> list[Stage]:
    """character-3d on an earlier version's rig: the joints move, then motions and checks as usual."""
    joints.parse(p.get("joints"))        # a bad list fails before anything runs
    version = str(p["joint_version"]).strip()
    stages = _character_3d_stages({**p, "joint_version": None, "fix_version": None, "skin_version": None,
                                   "graft_version": None, "neck_cut": None, "hero_face": "no",
                                   "source": "import", "path": "-"})
    after = stages[next(i for i, s in enumerate(stages) if s.id == "rig") + 1:]
    return [Stage("base", builtin=_joint_base, title=f"Take the rig of {version}",
                  params={"version": version}, marks="processed"),
            Stage("rig", builtin=_move_joints, title="Move the joints", params={"joints": p["joints"]},
                  inputs={"mesh": "base:mesh", "report": "base:report"}, marks="processed"),
            *after]


# --- rigging and motions on a version ----------------------------------------------------------------

def _four_legged(old: dict) -> bool:
    """Whether a version was rigged, or animated, as a quadruped. A built-in pipeline says so in its
    parameters; a workflow in a node's `body` or `rigged`, written there or taken from an input."""
    params = old.get("params") or {}
    graph = old.get("workflow") or {}
    said = [params.get("body")]
    for node in graph.get("nodes", []):
        for name in ("body", "rigged"):
            value = (node.get("params") or {}).get(name)
            if isinstance(value, dict):    # {"input": name}: what the run gave, else the default
                given = value.get("input")
                value = params.get(given) or ((graph.get("inputs") or {}).get(given) or {}).get("default")
            said.append(value)
    return "quadruped" in said


def _rigged_version(state: RunState, ctx: StageContext) -> StageOutput:
    """An earlier version's finished model, to rig it or to animate its rig."""
    version = ctx.params["version"]
    old = state.library.get_version(state.record["asset_id"], version)
    main = old.get("main_artifact")
    if old["artifacts"].get(main, {}).get("kind") != "mesh.glb":
        raise StageFailed(f"{version} has no model")
    _, files, kinds, licences = _take(state, ctx, version, {"mesh": main}, ("mesh",))
    if ctx.params.get("rigged"):
        if not glb._load(files["mesh"])[0].get("skins"):
            raise StageFailed(f"{version} has no rig: rig it first (character-3d with from_version)")
        if _four_legged(old) and ctx.params["rigged"] != "quadruped":
            raise StageFailed(f"{version} stands on four legs: pass body=quadruped")
    return StageOutput(files, kinds=kinds, licences=licences, metadata={"from_version": version})


def _bind_parts(state: RunState, ctx: StageContext) -> StageOutput:
    """Eyes or props hung off a bone become part of the skin, which every motion tool reads."""
    out = ctx.work_dir / "character.glb"
    parts = glb.rigid_parts(ctx.inputs["mesh"])
    if parts:
        exe = blender_exe()
        if not exe:
            raise StageFailed("Blender not found (set APOLLO_BLENDER)")
        try:
            procs.run([exe, "--background", "--factory-startup", "--python-exit-code", "1", "--python",
                       kiln_rig.KILN / "bind_rigid_parts.py", "--", ctx.inputs["mesh"], out],
                      ctx.log, cwd=ctx.work_dir, timeout_s=900, cancelled=ctx.cancelled)
        except procs.ProcessFailed as e:
            raise StageFailed(str(e)) from None
    else:
        shutil.copy2(ctx.inputs["mesh"], out)
    return StageOutput({"mesh": out}, kinds={"mesh": "mesh.glb"}, metadata={"bound": parts})


def _motions(p: dict, animal: bool) -> str:
    """The motions asked, checked against what the rig can have, as one comma list."""
    names = [m.strip() for m in str(p.get("motions") or "").split(",") if m.strip()]
    known = set(kiln_rig.GAITS) if animal else set(kiln_rig.catalogue())
    other = sorted(set(names) - known)
    if other and animal:
        raise ValueError(f"a four-legged animal has idle and walk, not {', '.join(other)}")
    if other:
        raise ValueError(f"no preset motion {', '.join(other)}; there are {', '.join(sorted(known))}")
    if len(set(names)) != len(names):
        raise ValueError("a motion is asked twice")
    return ",".join(names)


def _animate_stage(p: dict, mesh: str, motions: str, animal: bool) -> Stage:
    params: dict = {"motions": motions}
    if animal:
        period = _number(p, "period", None, whole=True)
        lid = str(p.get("lid_blink") or "").strip()
        if lid and not re.fullmatch(r"[XYZ]:-?\d+(\.\d+)?", lid):
            raise ValueError("lid_blink is the closing axis and angle of the eyelid bones, like Y:114")
        params |= {"period": period, "stride": _number(p, "stride", None), "crouch": _number(p, "crouch", None),
                   "lid_blink": lid}
    else:
        take = str(p.get("take") or "A").upper()
        if take not in ("A", "B"):
            raise ValueError(f"take must be A or B, not {take!r}")
        no_fix = ",".join(n.strip() for n in str(p.get("no_fix") or "").split(",") if n.strip())
        if set(no_fix.split(",")) - {"", "feet", "arms"}:
            raise ValueError("no_fix is feet, arms or both")
        params |= {"speed": _number(p, "speed", 1.0), "take": take, "loop": "yes" if _yes(p, "loop", "yes") else "no",
                   "no_fix": no_fix,
                   **{name: "yes" if _yes(p, name, "no") else "no" for name in ("stiff_fingers", "calm", "blink")}}
    return Stage("animate", capability="mesh.animate.quadruped" if animal else "mesh.animate",
                 provider="kiln-quadruped" if animal else "kiln-motions",
                 title="Walk and idle cycles" if animal else "Play preset motions",
                 inputs={"mesh": mesh}, params=params, marks="processed", timeout_s=1800)


def _text_stage(p: dict, mesh: str, prompts: list[str]) -> Stage:
    params = {"prompts": "\n".join(prompts),
              "reps": _number(p, "text_reps", 4, whole=True), "take": _number(p, "text_take", 1, whole=True),
              "seed": None if p.get("text_seed") in (None, "") else int(p["text_seed"]),
              "cfg": _number(p, "text_cfg", None),
              "loop": "yes" if _yes(p, "text_loop", "yes") else "no",
              "annotation": str(p.get("text_annotation") or "").strip(),
              "force": "yes" if _yes(p, "force", "no") else "no"}
    return Stage("animate", capability="mesh.animate.text", provider="unimate", title="Motion from the description",
                 inputs={"mesh": mesh}, params=params, marks="generated", timeout_s=7200)


def _animate_3d_stages(p: dict) -> list[Stage]:
    """animate-3d: motions for a model that already has a rig. Nothing is meshed or rigged again."""
    version = _required(p, "from_version", "the rigged version to animate")
    body = p.get("body") or "humanoid"
    if body not in ("humanoid", "quadruped"):
        raise ValueError(f"body must be humanoid or quadruped, not {body!r}")
    animal = body == "quadruped"
    prompts = kiln_rig.prompts_of(p.get("text_motions"))
    if prompts and str(p.get("motions") or "").strip():
        raise ValueError("preset motions and text_motions make separate versions: UniMate re-poses the rig, so "
                         "give one of them per run")
    motions = _motions(p, animal)
    if not motions and not prompts:
        raise ValueError("name the motions, or describe them (text_motions)")
    stages = [Stage("base", builtin=_rigged_version, title=f"Take the rig of {version}",
                    params={"version": version, "rigged": body}, marks="generated"),
              Stage("bind", builtin=_bind_parts, title="Fold loose parts into the skin",
                    inputs={"mesh": "base:mesh"}, marks="processed"),
              _animate_stage(p, "bind:mesh", motions, animal) if motions else _text_stage(p, "bind:mesh", prompts)]
    final = "animate:mesh"
    if _yes(p, "web_copy", "no"):
        stages.append(_web_stage({"mesh": final}))
    stages += [
        Stage("validate", builtin=_validate_character, title="Validate (character-3d profile)", marks="validated",
              inputs={"mesh": final},
              params={"max_triangles": _number(p, "max_triangles", None, whole=True),
                      "max_texture_px": _number(p, "max_texture_px", 2048, whole=True)},
              approval="after"),
        Stage("preview", capability="render.preview.png", provider="blender-thumbnail", title="Preview thumbnail",
              inputs={"mesh": final}, params={"size": 512}, timeout_s=600, optional=True),
    ]
    engine = engines.get(p.get("engine") or "godot")
    return stages + engines.engine_tail_stages(
        engine, p, final, timeout_s=900 if engine.id in ("godot", "unreal", "unity") else None,
        engine_marks="engine-verified", approval_before_package=True, extras=_web_copy(stages))


def _character_3d_stages(p: dict) -> list[Stage]:
    """character-3d: import a mesh or make one from a picture, process it skin-safe, rig it,
    play preset motions on it, validate, engine-check, package."""
    if p.get("joint_version"):
        return _joint_stages(p)
    if p.get("fix_version"):
        return _spot_fix_stages(p, _character_3d_stages({**p, "fix_version": None, "skin_version": None,
                                                         "source": "import", "path": "-"}))
    if p.get("skin_version"):
        return _skin_stages(p, _character_3d_stages({**p, "skin_version": None, "source": "import", "path": "-"}), True)
    height = _number(p, "target_height_m", None)
    budget = _number(p, "max_triangles", 20000, whole=True)
    texture = _number(p, "max_texture_px", 2048, whole=True)
    body = p.get("body") or "humanoid"
    if body not in ("humanoid", "quadruped"):
        raise ValueError(f"body must be humanoid or quadruped, not {body!r}")
    animal = body == "quadruped"
    facing = p.get("facing") or "front"
    if facing not in _FACING:
        raise ValueError(f"facing must be one of {', '.join(_FACING)}, not {facing!r}")
    rigger = p.get("provider.rig") or ("skintokens" if animal else "blender-rigify")
    motions = ",".join(m.strip() for m in str(p.get("motions") or "").split(",") if m.strip())
    ears = str(p.get("ears") or "").strip()
    if ears and len(ears.split(",")) != 6:
        raise ValueError("ears is six numbers in millimetres: left ear base X,Y,Z then tip X,Y,Z")
    from_version = str(p.get("from_version") or "").strip()
    bone_names = p.get("bone_names") or "keep"
    if bone_names not in ("keep", "unity"):
        raise ValueError(f"bone_names must be keep or unity, not {bone_names!r}")
    if (motions or bone_names == "unity") and rigger != "skintokens":
        raise ValueError("motions and Unity bone names need the SkinTokens rig (provider.rig=skintokens)")
    if animal:
        if rigger != "skintokens":
            raise ValueError("a four-legged animal needs the SkinTokens rig (provider.rig=skintokens)")
        if bone_names == "unity":
            raise ValueError("Unity Humanoid bone names are for humanoids")
    motions = _motions(p, animal)
    regraft = str(p.get("graft_version") or "").strip()
    source = "regraft" if regraft else "version" if from_version else p.get("source") or "import"
    hero = "yes" if regraft else p.get("hero_face") or "no"
    if hero not in ("yes", "no"):
        raise ValueError(f"hero_face must be yes or no, not {hero!r}")
    if _neck_cut(p) is not None and hero != "yes":
        raise ValueError("neck_cut is for a hero face (hero_face=yes, or graft_version)")
    if regraft and animal:
        raise ValueError("a hero face needs a humanoid")
    if hero == "yes" and not regraft:
        if source != "image" or animal:
            raise ValueError("a hero face needs a humanoid made from a picture (source=image)")
        if (p.get("provider.source") or "pixal3d") != "pixal3d":
            raise ValueError("a hero face needs Pixal3D (provider.source=pixal3d)")
    if regraft:
        stages = [Stage("base", builtin=_graft_base, title=f"Take the body and head of {regraft}",
                        params={"version": regraft}, marks="generated"),
                  _graft_stage(p, {name: f"base:{name}" for name in _GRAFT_INPUTS})]
        mesh = "graft:mesh"
    elif source == "version":
        stages = [Stage("source", builtin=_rigged_version, title=f"Take the model of {from_version}",
                        params={"version": from_version}, marks="generated")]
        mesh = "source:mesh"
    elif source == "image":
        seed = p.get("seed")
        if seed is None:
            seed = random.randrange(2 ** 31)
            p["seed"] = seed
        stages, mesh = _made_from_picture(p)
    else:
        stages = [Stage("source", capability="source.import", provider="file-import", title="Import the mesh",
                        params={"path": _required(p, "path", "a model file"), "licence": p.get("licence") or "unknown",
                                "licence_note": p.get("licence_note") or ""}, marks="generated")]
        mesh = "source:source"
    if hero == "yes" and not regraft:
        stages += _hero_stages(p, seed, mesh, budget, texture)
        mesh = "graft:mesh"
    if animal or _FACING[facing]:
        stages.append(Stage("face-front", builtin=_face_front, title="Turn it to face forward",
                            params={"degrees": _FACING[facing], "square": animal}, inputs={"mesh": mesh},
                            marks="generated"))
        mesh = "face-front:mesh"
    stages += [
        Stage("inspect-raw", capability="mesh.inspect", provider="gltf-inspect", title="Measure the raw mesh",
              inputs={"mesh": mesh}, timeout_s=300),
        Stage("process", capability="mesh.process", provider="blender-process", title="Clean up for a game engine",
              inputs={"mesh": mesh}, marks="processed", timeout_s=1800,
              params={"cleanup": _cleanup(p), "max_triangles": budget, "target_height_m": height,
                      "join": hero == "yes", "make_uvs": True,
                      "upright": _upright(p, False), "max_texture_px": texture,
                      "texture_format": _texture_format(p)}),
        Stage("rig", capability="mesh.rig", provider=rigger, title="Rig the character",
              inputs={"mesh": "process:mesh"}, marks="processed", timeout_s=1800,
              params={"target_height_m": height, "skin": True, **({"body": body} if animal else {}),
                      **{k: p[k] for k in ("allow_missing", "lids", "ears") if p.get(k) and rigger == "skintokens"}}),
    ]
    rigged = "rig:mesh"
    if motions:
        stages.append(_animate_stage(p, rigged, motions, animal))
        rigged = "animate:mesh"
    if bone_names == "unity":
        stages.append(Stage("bone-names", builtin=_unity_bone_names, title="Unity Humanoid bone names",
                            inputs={"mesh": rigged}, marks="processed"))
        rigged = "bone-names:mesh"
    if _yes(p, "web_copy", "no"):
        stages.append(_web_stage({"mesh": rigged}))
    stages += [
        Stage("validate", builtin=_validate_character, title="Validate (character-3d profile)", marks="validated",
              inputs={"mesh": rigged, "processing": "rig:report"},
              params={"max_triangles": budget, "target_height_m": height, "max_texture_px": texture},
              approval="after"),
        Stage("preview", capability="render.preview.png", provider="blender-thumbnail", title="Preview thumbnail",
              inputs={"mesh": rigged}, params={"size": 512}, timeout_s=600, optional=True),
    ]
    engine = engines.get(p.get("engine") or "godot")
    stages += engines.engine_tail_stages(
        engine, p, rigged,
        timeout_s=900 if engine.id in ("godot", "unreal", "unity") else None,
        engine_marks="engine-verified",
        approval_before_package=True,
        extras=_web_copy(stages),
    )
    return stages


HEAD_SHARE = 1 / 3        # of the triangle budget; the head's own texture is what sharpens the face


def _hero_stages(p: dict, seed: int, body: str, budget: int, texture: int) -> list[Stage]:
    """The head again, built on its own from an upscaled crop so the face gets all of the engine's
    detail, then grafted onto the body. A throwaway rig of the body says where the head is."""
    head_budget = int(budget * HEAD_SHARE)

    def reduce(stage_id: str, mesh: str, triangles: int, title: str) -> Stage:
        return Stage(stage_id, capability="mesh.process", provider="blender-process", title=title,
                     inputs={"mesh": mesh}, marks="generated", timeout_s=1800,
                     params={"max_triangles": triangles, "target_height_m": None, "join": True, "make_uvs": True,
                             "upright": False, "max_texture_px": texture, "texture_format": "keep"})

    stages = [
        reduce("body-process", body, budget - head_budget, "Reduce the body"),
        Stage("body-rig", capability="mesh.rig", provider="skintokens", title="Find the head",
              inputs={"mesh": "body-process:mesh"}, marks="generated", timeout_s=1800,
              params={"target_height_m": None, "skin": True}),
        Stage("head-crop", capability="image.head-crop", provider="head-crop", title="Crop and upscale the head",
              inputs={"body": "body-process:mesh", "rig": "body-rig:mesh", "cutout": "cutout:image"},
              marks="generated", timeout_s=900),
        Stage("head-cutout", capability="image.remove-background", provider="birefnet", title="Cut out the head",
              inputs={"image": "head-crop:image"}, marks="generated"),
        Stage("head-source", capability="mesh.generate.from-image", provider="pixal3d", title="Make the head",
              params={"seed": seed}, inputs={"image": "head-cutout:image"}, marks="generated"),
    ]
    head = "head-source:mesh"
    for paint in _pixel_match(p, "pixal3d"):
        paint.id, paint.title = "head-pixel-match", "Paint the head from the picture"
        paint.inputs = {k: v.replace("source:", "head-source:") for k, v in paint.inputs.items()}
        stages.append(paint)
        head = "head-pixel-match:mesh"
    return stages + [
        reduce("head-process", head, head_budget, "Reduce the head"),
        _graft_stage(p, dict(_GRAFT_INPUTS)),
    ]


_MOTION_PARAMS = (
    ParamSpec("loop", "Seamless loops", "choice", "yes", ["yes", "no"],
              help="also cut each repeating preset into an in-place _loop clip"),
    ParamSpec("speed", "Motion speed", "number", None, help="above 1 plays faster; empty is 1"),
    ParamSpec("take", "Take", "choice", "A", ["A", "B"], help="each preset was made twice"),
    ParamSpec("stiff_fingers", "Stiff fingers", "choice", "no", ["no", "yes"]),
    ParamSpec("calm", "Calmer gait", "choice", "no", ["no", "yes"],
              help="less hip and head swing in walk, run and sneak, for a big head"),
    ParamSpec("blink", "Blink", "choice", "no", ["no", "yes"], help="humanoid: needs bones LeftEye and RightEye"),
    ParamSpec("no_fix", "Skip corrections", "text", None, help="feet, arms or feet,arms: to compare"),
    ParamSpec("period", "Gait period (frames)", "number", None, help="quadruped: frames of a walk cycle, 32"),
    ParamSpec("stride", "Stride", "number", None, help="quadruped: share of the body length"),
    ParamSpec("crouch", "Crouch", "number", None, help="quadruped: share of a leg the hips drop"),
    ParamSpec("lid_blink", "Eyelid closing", "text", None, help="quadruped: axis and angle, e.g. Y:114"),
)


CHARACTER_3D = Pipeline(
    id="character-3d", title="3D character", category="character",
    description="A rigged character for a game engine: import a mesh, clean it up in Blender (skin-safe), "
                "rig it with Blender Rigify, validate it, check it imports in Godot, and package it.",
    params=[
        ParamSpec("path", "GLB file", "file", None, help="A character mesh (GLB/GLTF), one character",
                  show_when={"source": ["import"]}),
        ParamSpec("licence", "File's licence", "choice", "unknown",
                  ["unknown", "not-applicable", "commercial-clear", "conditional", "non-commercial"],
                  help="what you know about the file's rights; recorded as your declaration, not as verified"),
        ParamSpec("licence_note", "Licence note", "text", None),
        ParamSpec("seed", "Seed", "number", 1),
        ParamSpec("target_height_m", "Height (m)", "number", 1.8, help="scaled to this; leave empty to keep"),
        ParamSpec("max_triangles", "Triangle budget", "number", None,
                  help="empty: the most for the asset's detail tier, else 20,000"),
        ParamSpec("cleanup", "Reduce by", "choice", "auto", ["auto", "rebuild", "quads", "decimate"],
                  help="auto: rebuild only a heavy, broken mesh · rebuild: a new sealed surface with baked "
                       "textures · quads: the same with quad topology · decimate: collapse edges only"),
        ParamSpec("max_texture_px", "Max texture size (px)", "number", 2048),
        ParamSpec("source", "Where the mesh comes from", "choice", "import", ["import", "image"],
                  "image: a picture of the character standing in an A or T pose"),
        ParamSpec("image", "Picture of the character", "file", None, show_when={"source": ["image"]}),
        ParamSpec("picture_model", "Picture model", "choice", "flux", ["flux", "qwen"],
                  help="draws the pictures: FLUX.2 Klein, or Qwen-Image (approve its licence warning first)"),
        ParamSpec("back_view", "Back of the subject", "choice", "none", ["none", "draw"],
                  help="draw: the back is drawn from the front picture and both shape the model",
                  show_when={"source": ["image"]}),
        ParamSpec("back_image", "Picture from behind", "file", None,
                  help="your own back view: same pose, size and framing; used instead of drawing one",
                  show_when={"source": ["image"]}),
        ParamSpec("side_view", "Sides of the subject", "choice", "none", ["none", "draw"],
                  help="draw: the right side is drawn and mirrored for the left; needs a back view",
                  show_when={"source": ["image"]}),
        ParamSpec("right_image", "Picture of its right side", "file", None,
                  help="seen from its right, its front pointing to the picture's right edge",
                  show_when={"source": ["image"]}),
        ParamSpec("left_image", "Picture of its left side", "file", None,
                  help="optional; without it the right side is mirrored", show_when={"source": ["image"]}),
        ParamSpec("approve_cutout", "Check the cut-out first", "choice", "no", ["no", "yes"],
                  help="yes: wait for your approval of the background removal before the mesh is made (needs BiRefNet)",
                  show_when={"source": ["image"]}),
        ParamSpec("pixel_match", "Paint from the picture", "choice", "yes", ["yes", "no"],
                  help="copy the picture's own pixels onto the parts it can see", show_when={"source": ["image"]}),
        ParamSpec("image_licence", "Picture's licence", "choice", "unknown",
                  ["unknown", "not-applicable", "commercial-clear", "conditional", "non-commercial"],
                  show_when={"source": ["image"]}),
        ParamSpec("upright", "Stand it upright", "choice", "auto", ["auto", "yes", "no"],
                  help="auto: off. The straightening is made for props and tips a character with its arms out"),
        ParamSpec("provider.rig", "Rig", "choice", "blender-rigify", ["blender-rigify", "skintokens"],
                  help="skintokens: learned skeleton and weights, needed for motions and for animals"),
        ParamSpec("hero_face", "Hero face", "choice", "no", ["no", "yes"],
                  help="build the head again on its own from an upscaled crop, for a sharper face; "
                       "a second 3D build, so it takes much longer", show_when={"source": ["image"]}),
        ParamSpec("neck_cut", "Neck cut (% of height)", "number", None,
                  help="hero face: where the new head ends and the body's collar begins, when the neckline "
                       "comes out ragged; a little above the bottom of the head's range in the graft report. "
                       "Empty swaps the whole head region"),
        ParamSpec("graft_version", "Graft again from version", "text", None,
                  help="e.g. v0001: reuse that hero version's body and head and only redo the graft, rig and "
                       "motions, to try another neck cut in minutes"),
        ParamSpec("body", "Body", "choice", "humanoid", ["humanoid", "quadruped"],
                  help="quadruped: a standing four-legged animal (rig: skintokens); set the height to its own"),
        ParamSpec("facing", "Where the head points", "choice", "front", ["front", "left", "right", "back"],
                  help="in the picture or file, seen from the front; it is turned to face forward"),
        ParamSpec("motions", "Motions", "text", None,
                  help="comma separated: " + ", ".join(sorted(kiln_rig.catalogue()))
                       + "; a quadruped has idle and walk", show_when={"provider.rig": ["skintokens"]}),
        *_MOTION_PARAMS,
        ParamSpec("from_version", "Rig the model of version", "text", None,
                  help="e.g. v0001: take that version's model (an imported one, say) instead of a file"),
        ParamSpec("allow_missing", "Bones the rig may lack", "text", None,
                  help="comma separated, e.g. RightHand for a hand fused to the body",
                  show_when={"provider.rig": ["skintokens"]}),
        ParamSpec("lids", "Eyelid objects", "text", None,
                  help="comma separated names of separate eyelid shells: they get bones",
                  show_when={"provider.rig": ["skintokens"]}),
        ParamSpec("ears", "Ear bones", "text", None,
                  help="left ear base and tip in mm, X,Y,Z,X,Y,Z; the right ear is mirrored",
                  show_when={"provider.rig": ["skintokens"]}),
        ParamSpec("joint_version", "Move joints of version", "text", None,
                  help="e.g. v0001: that version's rig with some joints moved, then its motions again"),
        ParamSpec("joints", "Joints to move", "textarea", None,
                  help="name=dx,dy,dz; … in metres: x to the model's left, y up, z forward"),
        ParamSpec("bone_names", "Bone names", "choice", "keep", ["keep", "unity"],
                  help="unity: names Unity's Humanoid avatar maps by itself", show_when={"provider.rig": ["skintokens"]}),
        ParamSpec("web_copy", "Compressed web copy", "choice", "no", ["no", "yes"],
                  help="also write .web.glb files with gltfpack (meshopt; needs a loader that reads it)"),
        ParamSpec("texture_format", "Texture format", "choice", "keep", ["keep", "webp"]),
        ParamSpec("skin_version", "New skin for version", "text", None,
                  help="e.g. v0001: new paint on that version's shape, so its rig and motions still fit"),
        ParamSpec("skin", "What to change", "text", None, help="e.g. make the skirt gold"),
        ParamSpec("skin_seed", "Skin seed", "number", None, help="another number draws the new picture again"),
        ParamSpec("fix_version", "Fix spots on version", "text", None,
                  help="e.g. v0001: reuse that version's mesh and repair the marked spots"),
        ParamSpec("spots", "Spots", "textarea", None,
                  help="mode,x,y,z,size; … with mode fill, smooth or repaint"),
        ParamSpec("brushes", "Picture brush", "textarea", None,
                  help='[{"on": "front" or "back", "mask": a PNG, white where painted, "text": what goes there}]',
                  show_when={"source": ["image"]}),
    ],
    build=_character_3d_stages, main_artifact="rig:mesh", follow_validate=True)

# --- prop-sheet-3d ---------------------------------------------------------------------------------


def _sheet_props(state: RunState, made: str) -> list[str]:
    """The prop names the split made, in reading order."""
    return sorted(a["name"] for a in state.record["artifacts"].values()
                  if a["stage"] == made and a["name"].startswith("prop_") and "_lod" not in a["name"])


def _validate_sheet(state: RunState, ctx: StageContext) -> StageOutput:
    details = {p["name"]: p for p in read_json(ctx.inputs["report"])["props"]}
    results = {}
    made = _stage_of(state, ctx.inputs["report"])
    for name in _sheet_props(state, made):
        mesh = state.artifact_path(f"{made}:{name}")
        params = {**ctx.params, "target_height_m": details[name]["height_m"]}
        results[name] = validation.validate_prop_3d(mesh, params, details[name]["processing"]).to_dict()
    out = ctx.work_dir / "validation.json"
    out.write_text(json.dumps({"profile": "prop-3d", "props": results}, indent=2))
    passed = all(r["passed"] for r in results.values())
    counts = {k: sum(r["counts"][k] for r in results.values()) for k in next(iter(results.values()))["counts"]}
    state.record["validation"] = {"profile": "prop-3d", "passed": passed, "counts": counts,
                                  "report": out.relative_to(state.version_dir).as_posix(), "stage": made}
    if not passed:
        failed = [n for n, r in results.items() if not r["passed"]]
        raise StageFailed(f"validation failed for {', '.join(failed)}; see the report")
    return StageOutput({"report": out}, kinds={"report": "report.json"}, metadata=counts)


def _package_sheet(state: RunState, ctx: StageContext) -> StageOutput:
    record = state.record
    asset = state.library.get(record["asset_id"])
    engine = record["params"].get("engine") or asset.get("engine", "godot")
    name = slug(asset["name"])
    pkg = ctx.work_dir / name
    pkg.mkdir(parents=True)
    files = {}
    made = record["validation"].get("stage") or "props"
    for art in record["artifacts"].values():
        if art["stage"] == made and art["kind"] == "mesh.glb":
            prop = art["name"].removeprefix("web_").replace("_lod", "_LOD")
            suffix = ".web.glb" if art["name"].startswith("web_") else ".glb"
            files[art["name"]] = pkg / f"{name}_{prop}{suffix}"
            shutil.copy2(state.version_dir / art["path"], files[art["name"]])
    files["validation"] = pkg / "validation.json"
    shutil.copy2(state.version_dir / record["validation"]["report"], files["validation"])
    main = record["artifacts"][f"{made}:{_sheet_props(state, made)[0]}"]
    files["licences"] = pkg / "LICENSES.md"
    files["licences"].write_text(_licences_md(record, main))
    manifest = {"schema": "apollo.asset-manifest/1", "exported_at": now(), "engine": engine,
                "asset": {k: asset[k] for k in ("id", "name", "category", "brief", "tags")},
                "version": record["version"], "pipeline": record["pipeline"], "params": record["params"],
                "plan": record["plan"], "artifacts": record["artifacts"], "validation": record.get("validation"),
                "licence": main.get("licence"), "files": {k: p.name for k, p in files.items()}}
    files["manifest"] = pkg / f"{name}.asset-manifest.json"
    files["manifest"].write_text(json.dumps(manifest, indent=2))
    dest = state.library.asset_dir(record["asset_id"]) / "exports" / engine / record["version"]
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(pkg, dest / name)
    kinds = {k: "mesh.glb" for k in files if k.startswith(("prop_", "web_"))}
    return StageOutput(files, kinds={**kinds, "manifest": "report.json", "licences": "text.markdown",
                                     "validation": "report.json"}, metadata={"export_dir": str(dest / name)})


def _prop_sheet_stages(p: dict) -> list[Stage]:
    """One picture (or GLB) holding several props -> each split out, cleaned, validated and packaged."""
    budget = _number(p, "max_triangles", 5000, whole=True)
    texture = _number(p, "max_texture_px", 2048, whole=True)
    seed = p.get("seed")
    if seed is None:
        seed = random.randrange(2 ** 31)
        p["seed"] = seed
    stages: list[Stage] = []
    if (p.get("source") or "image") == "image":
        stages, mesh = _made_from_picture(p)
    else:
        stages.append(Stage("source", capability="source.import", provider="file-import", title="Import the sheet mesh",
                            params={"path": _required(p, "path", "a model file"), "licence": p.get("licence") or "unknown",
                                    "licence_note": p.get("licence_note") or ""}, marks="generated"))
        mesh = "source:source"
    stages += [
        Stage("props", capability="mesh.split-props", provider="blender-props", title="Split into props",
              inputs={"mesh": mesh}, marks="processed", timeout_s=3600,
              params={"max_triangles": budget, "target_height_m": _number(p, "target_height_m", None),
                      "lods": _levels({"lods": p.get("lods", "2")}), "max_texture_px": texture, "upright": True,
                      "texture_format": _texture_format(p), "cleanup": _cleanup(p),
                      "lod_bake": _yes(p, "lod_bake", "yes"), "web_copy": _yes(p, "web_copy", "no")}),
        Stage("validate", builtin=_validate_sheet, title="Validate each prop", marks="validated",
              inputs={"report": "props:report"}, params={"max_triangles": budget, "max_texture_px": texture},
              approval="after"),
        Stage("package", builtin=_package_sheet, title="Package the props", inputs={"report": "validate:report"},
              marks="exported", approval="before"),
    ]
    return stages


PROP_SHEET_3D = Pipeline(
    id="prop-sheet-3d", title="Prop sheet", category="prop",
    description="Several props from one picture: make one mesh of the whole sheet, split it, clean and validate "
                "each prop, and package them together. No engine import check yet.",
    params=[
        ParamSpec("source", "Where the sheet comes from", "choice", "image", ["image", "import"],
                  "image: a picture of separate props with space between them · import: a GLB holding them"),
        ParamSpec("image", "Picture of the props", "file", None, show_when={"source": ["image"]}),
        ParamSpec("approve_cutout", "Check the cut-out first", "choice", "no", ["no", "yes"],
                  help="yes: wait for your approval of the background removal before the mesh is made (needs BiRefNet)",
                  show_when={"source": ["image"]}),
        ParamSpec("pixel_match", "Paint from the picture", "choice", "yes", ["yes", "no"],
                  help="copy the picture's own pixels onto the parts it can see", show_when={"source": ["image"]}),
        ParamSpec("image_licence", "Picture's licence", "choice", "unknown",
                  ["unknown", "not-applicable", "commercial-clear", "conditional", "non-commercial"],
                  show_when={"source": ["image"]}),
        ParamSpec("path", "Model file", "file", None, show_when={"source": ["import"]}),
        ParamSpec("licence", "File's licence", "choice", "unknown",
                  ["unknown", "not-applicable", "commercial-clear", "conditional", "non-commercial"],
                  show_when={"source": ["import"]}),
        ParamSpec("licence_note", "Licence note", "text", None),
        ParamSpec("seed", "Seed", "number", 1),
        ParamSpec("target_height_m", "Height of the tallest (m)", "number", 1.0, help="the others keep their relative size"),
        ParamSpec("max_triangles", "Triangles per prop", "number", None,
                  help="empty: the most for the asset's detail tier, else 5,000"),
        ParamSpec("cleanup", "Reduce by", "choice", "auto", ["auto", "rebuild", "quads", "decimate"],
                  help="auto: rebuild only a heavy, broken mesh · rebuild: a new sealed surface with baked "
                       "textures · quads: the same with quad topology · decimate: collapse edges only"),
        ParamSpec("web_copy", "Compressed web copy", "choice", "no", ["no", "yes"],
                  help="also write .web.glb files with gltfpack (meshopt; needs a loader that reads it)"),
        ParamSpec("texture_format", "Texture format", "choice", "keep", ["keep", "webp"],
                  help="webp: smaller files; Godot reads it, check other engines"),
        ParamSpec("max_texture_px", "Max texture size (px)", "number", 2048),
        ParamSpec("lod_bake", "Bake detail into lower levels", "choice", "yes", ["yes", "no"],
                  help="give each level its own textures and a normal map, so it keeps the relief it lost"),
        ParamSpec("lods", "Levels of detail", "choice", "2", ["0", "1", "2", "3"]),
    ],
    build=_prop_sheet_stages, main_artifact="props:prop_01")

# --- sprite-2d -------------------------------------------------------------------------------------

def _validate_sprites(state: RunState, ctx: StageContext) -> StageOutput:
    r = validation.Report("sprite-2d", str(ctx.inputs["report"]))
    colours, clear = ctx.params["colours"], ctx.params["transparent"]
    for s in read_json(ctx.inputs["report"])["sprites"]:
        name = s["name"]
        r.add(f"{name}.drawn", f"{name}: has something in it", "error", "pass" if s["shown_share"] > 0 else "fail",
              s["shown_share"], "more than 0")
        if clear:
            # A sprite that fills its box edge to edge (a tile, a card) is fine; say so, do not fail it.
            r.add(f"{name}.clear", f"{name}: has see-through pixels", "warning",
                  "pass" if s["clear_share"] > 0 else "fail", s["clear_share"], "more than 0",
                  "" if s["clear_share"] > 0 else "nothing was cut out around it")
        if colours:
            r.add(f"{name}.colours", f"{name}: colour limit", "error",
                  "pass" if s["colours"] <= colours else "fail", s["colours"], f"at most {colours}")
        r.add(f"{name}.size", f"{name}: size", "info", "pass", f"{s['width']}x{s['height']}")
    for n, grid in enumerate(read_json(ctx.inputs["report"]).get("grids", []), 1):
        r.add(f"picture{n}.grid", f"Picture {n}: real pixels from its grid", "warning", "pass" if grid else "fail",
              f"blocks of {grid['pitch_x']:.1f} px" + (", grid lines follow the edges" if grid["drifting"] else "")
              if grid else "no grid found", "a pixel grid",
              "" if grid else "shrunk to the size asked for instead: these are not the painted pixels")
    out = ctx.work_dir / "validation.json"
    out.write_text(json.dumps(r.to_dict(), indent=2), encoding="utf-8")
    state.record["validation"] = {"profile": "sprite-2d", "passed": r.passed, "counts": r.counts(),
                                  "report": out.relative_to(state.version_dir).as_posix()}
    if not r.passed:
        raise StageFailed("validation failed: see the report")
    return StageOutput({"report": out}, kinds={"report": "report.json"}, metadata=r.counts())


def _sprite_preview(state: RunState, ctx: StageContext) -> StageOutput:
    """The library's thumbnail: the atlas itself."""
    out = ctx.work_dir / "preview.png"
    shutil.copy2(ctx.inputs["image"], out)
    return StageOutput({"png": out}, kinds={"png": "image.png"})


def _package_sprites(state: RunState, ctx: StageContext) -> StageOutput:
    record = state.record
    asset = state.library.get(record["asset_id"])
    engine = record["params"].get("engine") or asset.get("engine", "godot")
    name = slug(asset["name"])
    pkg = ctx.work_dir / name
    pkg.mkdir(parents=True)
    files, kinds = {}, {}
    made = _stage_of(state, ctx.inputs["atlas"])
    for art in record["artifacts"].values():
        if art["stage"] == made and art["name"] != "report":
            fname = {"atlas_map": "atlas.json", "atlas": "atlas.png"}.get(
                art["name"], f"{art['name'][:-4]}.svg" if art["kind"] == "image.svg" else f"{art['name']}.png")
            files[art["name"]] = pkg / fname
            shutil.copy2(state.version_dir / art["path"], files[art["name"]])
            kinds[art["name"]] = art["kind"]
    files["validation"] = pkg / "validation.json"
    shutil.copy2(state.version_dir / record["validation"]["report"], files["validation"])
    main = record["artifacts"][f"{made}:atlas"]
    files["licences"] = pkg / "LICENSES.md"
    files["licences"].write_text(_licences_md(record, main), encoding="utf-8")
    manifest = {"schema": "apollo.asset-manifest/1", "exported_at": now(), "engine": engine,
                "asset": {k: asset[k] for k in ("id", "name", "category", "brief", "tags")},
                "version": record["version"], "parent": record.get("parent"), "pipeline": record["pipeline"],
                "params": record["params"], "plan": record["plan"], "artifacts": record["artifacts"],
                "validation": record.get("validation"), "licence": main.get("licence"),
                "files": {k: p.name for k, p in files.items()}}
    files["manifest"] = pkg / f"{name}.asset-manifest.json"
    files["manifest"].write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    dest = state.library.asset_dir(record["asset_id"]) / "exports" / engine / record["version"]
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(pkg, dest / name)
    return StageOutput(files, kinds={**kinds, "manifest": "report.json", "licences": "text.markdown",
                                     "validation": "report.json"}, metadata={"export_dir": str(dest / name)})


def _ranged(p: dict, name: str, default: int | None, low: int, high: int) -> int | None:
    n = _number(p, name, default, whole=True)
    if n is not None and not low <= n <= high:
        raise ValueError(f"{name} must be between {low} and {high}, not {n}")
    return n


def _shares(value, count: int, what: str) -> list[float]:
    numbers = [float(v) for v in value]
    if len(numbers) != count or not all(0 <= v <= 1 for v in numbers):
        raise ValueError(f"{what} must be {count} numbers from 0 to 1")
    return numbers


def _animation_parts(p: dict) -> list[dict] | None:
    """The parts to draw on their own: [{"name", "box": [x0, y0, x1, y1]}] with the box as shares of
    the whole picture. Optional: "describe" (what to draw), "seed", "pivot" [x, y], "from" (a version
    to reuse the drawing of) and "place" {"cx", "cy", "size", "angle"}."""
    given = p.get("parts")             # a version keeps a list; one typed into the form is still text
    if not given or (isinstance(given, str) and not given.strip()):
        return None
    shape = 'parts must be a list like [{"name": "arm", "box": [0.1, 0.2, 0.4, 0.6]}]'
    try:
        given = json.loads(given) if isinstance(given, str) else given
        parts = []
        for m in given:
            name = slug(str(m["name"]))
            part = {"name": name, "box": _shares(m["box"], 4, f"{name}: box")}
            if part["box"][0] >= part["box"][2] or part["box"][1] >= part["box"][3]:
                raise ValueError(f"{name}: a box needs x0 < x1 and y0 < y1")
            if m.get("describe"):
                part["describe"] = str(m["describe"])[:300]
            if m.get("seed") not in (None, ""):
                part["seed"] = int(m["seed"])
            if m.get("pivot"):
                part["pivot"] = _shares(m["pivot"], 2, f"{name}: pivot")
            if m.get("from"):
                part["from"] = str(m["from"])
            if m.get("place"):
                place = {k: float(m["place"][k]) for k in ("cx", "cy", "size", "angle")}
                if not (-0.5 <= place["cx"] <= 1.5 and -0.5 <= place["cy"] <= 1.5 and 0.01 <= place["size"] <= 2
                        and -360 <= place["angle"] <= 360):
                    raise ValueError(f"{name}: its place is out of range")
                part["place"] = place
            parts.append(part)
    except json.JSONDecodeError:
        raise ValueError(shape) from None
    except (KeyError, TypeError):
        raise ValueError(shape) from None
    names = [m["name"] for m in parts]
    if not parts or len(parts) > 24 or len(set(names)) != len(names) or {"atlas", "report", "assembled", "placement"} & set(names):
        raise ValueError("give 1 to 24 parts, each with its own name (not atlas, report, assembled or placement)")
    return parts


def _part_drawing(name: str):
    """Reuse a part an earlier version drew, so moving one does not draw it again."""
    def run(state: RunState, ctx: StageContext) -> StageOutput:
        version = ctx.params["version"]
        _, files, kinds, licences = _take(state, ctx, version, {"image": f"part-cut-{name}:image"}, ("image",))
        return StageOutput(files, kinds=kinds, licences=licences, metadata={"from_version": version})
    run.part = name
    return run


def _parts_base(state: RunState, ctx: StageContext) -> StageOutput:
    """The whole picture of an earlier 2D version, to make its parts from."""
    version = ctx.params["version"]
    old = state.library.get_version(state.record["asset_id"], version)
    ref = next((r for r in ("base:picture", "cutout-1:image") if r in old["artifacts"]), None)
    if ref is None or "cutout-2:image" in old["artifacts"]:
        raise StageFailed(f"parts are made from a version with one picture and a removed background, not {version}")
    _, files, kinds, licences = _take(state, ctx, version, {"picture": ref}, ("picture",))
    return StageOutput(files, kinds=kinds, licences=licences, metadata={"from_version": version})


def _sprite_stages(p: dict) -> list[Stage]:
    """A description or a picture -> cut out -> sprites and an atlas -> validated, packaged."""
    parts = _animation_parts(p)
    again = str(p.get("parts_version") or "").strip()
    source = "again" if again else p.get("source") or "prompt"
    if source not in ("prompt", "import", "again"):
        raise ValueError(f"source must be prompt or import, not {source!r}")
    for name, choices, default in (("background", ("transparent", "keep"), "transparent"),
                                   ("split", ("no", "yes"), "no"), ("style", ("smooth", "pixel"), "smooth"),
                                   ("shape", ("tight", "square"), "tight"),
                                   ("svg", ("no", "yes"), "no")):
        if (p.get(name) or default) not in choices:
            raise ValueError(f"{name} must be one of {', '.join(choices)}, not {p[name]!r}")
    clear = (p.get("background") or "transparent") == "transparent"
    split = (p.get("split") or "no") == "yes"
    if split and not clear:
        raise ValueError("splitting into separate sprites needs a transparent background")
    pixel = (p.get("style") or "smooth") == "pixel"
    size = _ranged(p, "size", None, 8, 4096)
    if parts and not again:
        raise ValueError("make the whole picture first, then its parts: give parts_version")
    if parts and (split or not clear or pixel):
        raise ValueError("animation parts are for smooth art with a transparent background, without splitting")
    colours = _ranged(p, "colours", None, 2, 256)
    redraw = (p.get("redraw") or "no") == "yes" and pixel
    canvas = str(p.get("pixel_canvas") or "64")
    if (p.get("redraw") or "no") not in ("no", "yes") or canvas not in ("32", "64", "96", "128"):
        raise ValueError("redraw must be no or yes, and pixel_canvas 32, 64, 96 or 128")
    block = _number(p, "block", None)
    if block is not None and not 2 <= block <= 128:
        raise ValueError(f"block must be between 2 and 128, not {block}")
    padding = _ranged(p, "padding", 2, 0, 256)

    stages: list[Stage] = []
    pictures: list[str] = []
    if again:
        stages.append(Stage("base", builtin=_parts_base, title=f"Take the picture of {again}",
                            params={"version": again}, marks="generated"))
        pictures.append("base:picture")
    elif source == "prompt":
        prompt = str(p.get("prompt") or p.get("brief") or "").strip()
        if not prompt:
            raise ValueError("say what to draw (prompt)")
        count = _ranged(p, "variations", 1, 1, 8)
        seed = p.get("seed")
        if seed in (None, ""):
            seed = random.randrange(2 ** 31)
        p["seed"] = seed
        shape = {k: _ranged(p, f"image_{k}", 768, 256, 2048) for k in ("width", "height")}
        for n in range(1, count + 1):
            stages.append(Stage(f"draw-{n}", capability="image.generate", provider=_painter(p, False),
                                title=f"Draw picture {n}", marks="generated", timeout_s=1800,
                                params={"prompt": prompt, "seed": int(seed) + n - 1, **shape,
                                        "steps": _ranged(p, "image_steps", 8 if _painter(p, False) == "qwen-image" else 4, 1, 50)}))
            pictures.append(f"draw-{n}:image")
    else:
        stages.append(Stage("reference", capability="source.import", provider="file-import", title="Import the picture",
                            params={"path": _required(p, "image", "a picture"),
                                    "licence": p.get("image_licence") or "unknown",
                                    "licence_note": p.get("licence_note") or ""}, marks="generated"))
        pictures.append("reference:source")
    if redraw and not again:
        for n, ref in enumerate(pictures, 1):
            stages.append(Stage(f"pixelize-{n}", capability="image.pixelize", provider="mflux-pixelize",
                                title=f"Redraw picture {n} as pixel art", inputs={"image": ref}, marks="generated",
                                timeout_s=1800, params={"canvas": int(canvas), "seed": int(p.get("seed") or 1)}))
            pictures[n - 1] = f"pixelize-{n}:image"
    if clear and not again:
        for n, ref in enumerate(pictures, 1):
            stages.append(Stage(f"cutout-{n}", capability="image.remove-background", provider="birefnet",
                                title=f"Remove the background of picture {n}", inputs={"image": ref},
                                marks="generated"))
            pictures[n - 1] = f"cutout-{n}:image"
    inputs: dict[str, str] = {f"image_{n}": ref for n, ref in enumerate(pictures, 1)}
    if parts:
        # Each part is drawn whole from the whole picture, then fitted back into its box.
        for n, part in enumerate(parts, 1):
            name = part["name"]
            if part.get("from"):
                stages.append(Stage(f"part-cut-{name}", builtin=_part_drawing(name), marks="generated",
                                    title=f"Take {name} of {part['from']}",
                                    params={"version": part["from"], "part": name}))
                continue
            seed = part.get("seed", int(p.get("seed") or 1) + n)
            stages.append(Stage(f"part-{name}", capability="image.part", provider="mflux-part", title=f"Draw {name}",
                                inputs={"image": pictures[0]}, marks="generated", timeout_s=1800,
                                params={"what": part.get("describe") or name.replace("-", " "), "seed": seed}))
            stages.append(Stage(f"part-cut-{name}", capability="image.remove-background", provider="birefnet",
                                title=f"Remove the background of {name}", inputs={"image": f"part-{name}:image"},
                                marks="generated"))
        stages.append(Stage("place", capability="image.place-parts", provider="place-parts",
                            title="Put the parts in place", marks="processed", timeout_s=1800, params={"parts": parts},
                            inputs={"reference": pictures[0],
                                    **{f"part_{m['name']}": f"part-cut-{m['name']}:image" for m in parts}}))
        inputs = {"placement": "place:placement"}
    stages += [
        Stage("sprites", capability="image.sprites", provider="sprite-process", title="Make the sprites",
              inputs=inputs, marks="processed", timeout_s=900,
              params={"transparent": clear, "split": split, "size": size, "pixel": pixel, "colours": colours,
                      "padding": padding, "square": (p.get("shape") or "tight") == "square",
                      "svg": (p.get("svg") or "no") == "yes", "block": block if pixel and not redraw else None,
                      "lattice": 8 if redraw else None}),
        Stage("preview", builtin=_sprite_preview, title="Preview", inputs={"image": "sprites:atlas"}),
        Stage("validate", builtin=_validate_sprites, title="Check the sprites", marks="validated",
              inputs={"report": "sprites:report"}, params={"colours": colours, "transparent": clear},
              approval="after"),
        Stage("package", builtin=_package_sprites, title="Package the sprites",
              inputs={"report": "validate:report", "atlas": "sprites:atlas"},
              marks="exported", approval="before"),
    ]
    return stages


_PICTURE_LICENCES = ["unknown", "not-applicable", "commercial-clear", "conditional", "non-commercial"]

SPRITE_2D = Pipeline(
    id="sprite-2d", title="2D image or sprite", category="sprite",
    description="Sprites, icons and other 2D pictures: draw from a description or bring a picture, cut out the "
                "background, resize or make pixel art, split a sheet, and pack an atlas. No engine import check.",
    params=[
        ParamSpec("source", "Where the picture comes from", "choice", "prompt", ["prompt", "import"],
                  "prompt: drawn from your description · import: a picture you have"),
        ParamSpec("prompt", "What to draw", "textarea", None, show_when={"source": ["prompt"]},
                  help="describe the subject and the style, e.g. a red potion bottle, flat cartoon icon"),
        ParamSpec("picture_model", "Picture model", "choice", "flux", ["flux", "qwen"], show_when={"source": ["prompt"]},
                  help="FLUX.2 Klein, or Qwen-Image (approve its licence warning first)"),
        ParamSpec("variations", "Variations", "number", 1, help="1 to 8 pictures of the same description",
                  show_when={"source": ["prompt"]}),
        ParamSpec("seed", "Seed", "number", 1, show_when={"source": ["prompt"]}),
        ParamSpec("image_width", "Drawing width (px)", "number", 768, show_when={"source": ["prompt"]}),
        ParamSpec("image_height", "Drawing height (px)", "number", 768, show_when={"source": ["prompt"]}),
        ParamSpec("image_steps", "Drawing steps", "number", None, show_when={"source": ["prompt"]},
                  help="empty: 4 for FLUX, 8 for Qwen-Image"),
        ParamSpec("image", "Picture", "file", None, show_when={"source": ["import"]}),
        ParamSpec("image_licence", "Picture's licence", "choice", "unknown", _PICTURE_LICENCES,
                  show_when={"source": ["import"]}),
        ParamSpec("licence_note", "Licence note", "text", None, show_when={"source": ["import"]}),
        ParamSpec("background", "Background", "choice", "transparent", ["transparent", "keep"],
                  help="keep: for full pictures such as cards and backgrounds"),
        ParamSpec("split", "Split into separate sprites", "choice", "no", ["no", "yes"],
                  help="for a sheet of items with space between them"),
        ParamSpec("style", "Art style", "choice", "smooth", ["smooth", "pixel"],
                  help="pixel: finds the painted pixel grid and keeps one real pixel per block; "
                       "ask for pixel art in your description"),
        ParamSpec("redraw", "Redraw as pixel art (model)", "choice", "no", ["no", "yes"], show_when={"style": ["pixel"]},
                  help="a model repaints the picture, smooth or not, on an exact pixel grid; needs XPixel "
                       "(Models & tools > Downloads) and Apple Silicon"),
        ParamSpec("pixel_canvas", "Pixel canvas", "choice", "64", ["32", "64", "96", "128"],
                  show_when={"style": ["pixel"], "redraw": ["yes"]},
                  help="real pixels along the picture's longest side; the subject fills part of it"),
        ParamSpec("block", "Block size (px)", "number", None, show_when={"style": ["pixel"]},
                  help="empty finds it; if the result looks wrong, give how wide one painted block is"),
        ParamSpec("size", "Longest side (px)", "number", None,
                  help="empty keeps the size; pixel art with a grid keeps its own pixels and ignores this"),
        ParamSpec("svg", "Also as SVG", "choice", "no", ["no", "yes"],
                  help="flat colour shapes; with separate or marked parts, one file with a group per part"),
        ParamSpec("parts", "Animation parts (JSON)", "textarea", None,
                  help="usually made with 'Animation parts' on a finished version: each is drawn whole on its own"),
        ParamSpec("parts_version", "Parts of version", "text", None,
                  help="e.g. v0001: that version's whole picture, without drawing it again"),
        ParamSpec("colours", "Colour limit", "number", None, help="2 to 256; one palette for the whole set"),
        ParamSpec("padding", "Margin (px)", "number", 2),
        ParamSpec("shape", "Canvas", "choice", "tight", ["tight", "square"]),
    ],
    build=_sprite_stages, main_artifact="sprites:atlas")

# --- change-3d: an approved Blender script on an earlier version's model (ADR 0008) ----------------

SCRIPT_LIMIT = 20_000


def _change_base(state: RunState, ctx: StageContext) -> StageOutput:
    version = ctx.params["version"]
    old = state.library.get_version(state.record["asset_id"], version)
    main = old.get("main_artifact")
    if old.get("pipeline") == "prop-sheet-3d":
        raise StageFailed("changing a prop sheet is not supported yet")
    if old["artifacts"].get(main, {}).get("kind") != "mesh.glb":
        raise StageFailed(f"{version} has no model to change")
    _, files, kinds, licences = _take(state, ctx, version, {"mesh": main}, ("mesh",))
    return StageOutput(files, kinds=kinds, licences=licences, metadata={"from_version": version})


def _keep_rig(state: RunState, ctx: StageContext) -> StageOutput:
    """A script may reshape or animate a rigged model, but not lose its bones or motions."""
    lost = []
    before, after = glb._load(ctx.inputs["before"])[0], glb._load(ctx.inputs["after"])[0]
    for what, names in (("bones", lambda d: {d["nodes"][j].get("name") for s in d.get("skins", []) for j in s["joints"]}),
                        ("animations", lambda d: {a.get("name") for a in d.get("animations", [])})):
        gone = sorted(str(n) for n in names(before) - names(after))
        if gone:
            lost.append(f"{what} {', '.join(gone[:8])}")
    if lost:
        raise StageFailed("the script lost " + " and ".join(lost))
    return StageOutput({})


def _change_script(state: RunState, ctx: StageContext) -> StageOutput:
    """The script as a file, so that it can be read before it is approved."""
    out = ctx.work_dir / "change.py"
    out.write_text(ctx.params["script"], encoding="utf-8")
    return StageOutput({"script": out}, kinds={"script": "text.python"})


def _change_stages(p: dict, create: bool = False) -> list[Stage]:
    version = None if create else _required(p, "change_version", "the version to change")
    script = str(p.get("script") or "")
    if not script.strip() or len(script) > SCRIPT_LIMIT:
        raise ValueError(f"give a Blender script of at most {SCRIPT_LIMIT} characters (script)")
    budget = _number(p, "max_triangles", 20000, whole=True)
    texture = _number(p, "max_texture_px", 2048, whole=True)
    engine = engines.get(p.get("engine") or "godot")
    taken = [] if create else [Stage("base", builtin=_change_base, title=f"Take the model of {version}",
                                     params={"version": version}, marks="generated")]
    kept = [] if create else [Stage("keep-rig", builtin=_keep_rig, title="Bones and motions are still there",
                                    inputs={"before": "base:mesh", "after": "change:mesh"})]
    textures = str(p.get("textures") or "")
    return [
        *taken,
        Stage("script", builtin=_change_script, title="Save the change script", params={"script": script},
              marks="generated"),
        Stage("change", capability="mesh.script", provider="blender-script", title="Run the change script",
              inputs={**({} if create else {"mesh": "base:mesh"}), "script": "script:script"},
              params={"textures": textures},
              marks="processed", approval="before", timeout_s=900),
        *kept,
        Stage("validate", builtin=_validate_prop, title="Validate (prop-3d profile)", marks="validated",
              inputs={"mesh": "change:mesh"}, params={"max_triangles": budget, "target_height_m": None,
                                                      "max_texture_px": texture},
              approval="after"),
        Stage("preview", capability="render.preview.png", provider="blender-thumbnail", title="Preview thumbnail",
              inputs={"mesh": "change:mesh"}, params={"size": 512}, timeout_s=600, optional=True),
        *engines.engine_tail_stages(engine, p, "change:mesh",
                                    timeout_s=900 if engine.id in ("godot", "unreal", "unity") else None,
                                    engine_marks="engine-verified", approval_before_package=True),
    ]


CHANGE_3D = Pipeline(
    id="change-3d", title="Change a model", category="prop",
    description="Change an earlier version with a Blender script. The script waits for a person to read and "
                "approve it, and the result is a new version.",
    params=[
        ParamSpec("change_version", "Version to change", "text", None, required=True, help="e.g. v0001"),
        ParamSpec("script", "Blender script", "textarea", None, required=True,
                  help="Python run in Blender with the model loaded (bpy and common imported; take objects from "
                       "common.mesh_objects(), not by name). It runs with your account's rights."),
        ParamSpec("textures", "Poly Haven textures", "text", None,
                  help="e.g. wood_planks:1k,rusty_metal:2k. CC0, downloaded after the script is approved; "
                       "the script reads their paths from TEXTURES"),
        ParamSpec("notes", "Notes it answers", "text", None, help="e.g. n1,n2"),
        ParamSpec("engine", "Engine", "choice", "godot", ["godot", "unreal", "unity", "generic"]),
        ParamSpec("max_triangles", "Triangle budget", "number", 20000),
        ParamSpec("max_texture_px", "Largest texture (px)", "number", 2048),
    ],
    build=_change_stages, main_artifact="change:mesh")

CREATE_3D = Pipeline(
    id="create-3d", title="Model from a script", category="prop",
    description="Build a new model with a Blender script. The script waits for a person to read and approve it.",
    params=[p for p in CHANGE_3D.params if p.name not in ("change_version", "notes")],
    build=lambda p: _change_stages(p, create=True), main_artifact="change:mesh")

def _copy_model(state: RunState, ctx: StageContext) -> StageOutput:
    """A model from a file, or from another asset's version with its licence records. With
    `base_version` the file is that version worked on elsewhere: its licences and finishes stay."""
    out = ctx.work_dir / "mesh.glb"
    licences: list[LicenceRecord] = []
    base = None
    if ctx.params.get("base_version"):
        old = state.library.get_version(state.record["asset_id"], ctx.params["base_version"])
        _, files, _, licences = _take(state, ctx, ctx.params["base_version"],
                                      {"before": old.get("main_artifact")}, ("before",))
        base = files["before"]
    if ctx.params.get("from_asset"):
        old = state.library.get_version(ctx.params["from_asset"], ctx.params["from_version"])
        art = old["artifacts"].get(old.get("main_artifact") or "")
        if not art or art.get("kind") != "mesh.glb":
            raise StageFailed("that version has no model")
        source = state.library.version_dir(ctx.params["from_asset"], ctx.params["from_version"]) / art["path"]
        licences = [LicenceRecord.from_dict(c) for c in (art.get("licence") or {}).get("components", [])]
    else:
        source = Path(ctx.params["path"]).expanduser()
        if not source.is_file():
            raise StageFailed(f"no such file: {source}")
        # Nobody has checked where an imported file came from.
        licences = [*licences, LicenceRecord("Imported model", "unknown")]
    try:
        take_model(source, out, ctx.work_dir)
        if base:
            finishes.carry_over(base, out)    # Blender's export knows no variants
    except ValueError as e:
        raise StageFailed(str(e)) from None
    kept = {"before": base} if base else {}
    return StageOutput({"mesh": out, **kept}, kinds={k: "mesh.glb" for k in ("mesh", *kept)}, licences=licences)


def _report_stages(p: dict, mesh: str) -> list[Stage]:
    """What is known about a model that was brought in or recoloured: checks that stop nothing, and
    a thumbnail."""
    return [
        Stage("validate", builtin=_validate_prop, title="Check the model", marks="validated",
              inputs={"mesh": mesh}, params={"report_only": True, "max_triangles": _number(p, "max_triangles", None, whole=True),
                                             "max_texture_px": _number(p, "max_texture_px", 2048, whole=True)}),
        Stage("preview", capability="render.preview.png", provider="blender-thumbnail", title="Preview thumbnail",
              inputs={"mesh": mesh}, params={"size": 512}, timeout_s=600, optional=True),
    ]


def _copy_stages(p: dict) -> list[Stage]:
    params = {k: p[k] for k in ("path", "from_asset", "from_version", "base_version") if p.get(k)}
    if not params.get("path") and not (params.get("from_asset") and params.get("from_version")):
        raise ValueError("give a model file (path), or an asset and version to copy")
    engine = engines.get(p.get("engine") or "godot")
    kept = [Stage("keep-rig", builtin=_keep_rig, title="Bones and motions are still there",
                  inputs={"before": "source:before", "after": "source:mesh"})] if params.get("base_version") else []
    return [Stage("source", builtin=_copy_model, title="Copy the model", params=params, marks="generated"),
            *kept,
            *_report_stages(p, "source:mesh"),
            *engines.engine_tail_stages(engine, p, "source:mesh", engine_marks="engine-verified")]


def _finish_model(state: RunState, ctx: StageContext) -> StageOutput:
    out = ctx.work_dir / "finishes.glb"
    try:
        report = finishes.add_finishes(ctx.inputs["mesh"], out, json.loads(ctx.params["finishes"]))
    except ValueError as e:
        raise StageFailed(str(e)) from None
    return StageOutput({"mesh": out}, kinds={"mesh": "mesh.glb"}, metadata=report)


def _finish_stages(p: dict) -> list[Stage]:
    version = _required(p, "change_version", "the version to add finishes to")
    wanted = p.get("finishes")
    if not wanted:
        raise ValueError("choose the finishes (finishes)")
    if not isinstance(wanted, str):      # the command line reads JSON values itself
        wanted = json.dumps(wanted)
    engine = engines.get(p.get("engine") or "godot")
    return [Stage("base", builtin=_change_base, title=f"Take the model of {version}",
                  params={"version": version}, marks="generated"),
            Stage("finishes", builtin=_finish_model, title="Add the finishes", inputs={"mesh": "base:mesh"},
                  params={"finishes": wanted}, marks="processed"),
            *_report_stages(p, "finishes:mesh"),
            *engines.engine_tail_stages(engine, p, "finishes:mesh", engine_marks="engine-verified")]


ANIMATE_3D = Pipeline(
    id="animate-3d", title="Animate a rigged model", category="character",
    description="Motions for a model that already has a rig: preset clips, four-legged walk and idle, or a "
                "described motion with UniMate (non-commercial). Loose parts are folded into the skin first.",
    params=[
        ParamSpec("from_version", "Rigged version", "text", None, required=True),
        ParamSpec("body", "Body", "choice", "humanoid", ["humanoid", "quadruped"]),
        ParamSpec("motions", "Preset motions", "text", None,
                  help="comma separated: " + ", ".join(sorted(kiln_rig.catalogue())) + "; a quadruped: idle, walk"),
        *_MOTION_PARAMS,
        ParamSpec("text_motions", "Described motions", "textarea", None,
                  help="one per line, e.g. An object waves. Needs UniMate; not together with preset motions"),
        ParamSpec("text_reps", "Samples per description", "number", 4),
        ParamSpec("text_take", "Sample to keep", "number", 1, help="when not looping"),
        ParamSpec("text_seed", "Seed", "number", None),
        ParamSpec("text_cfg", "Prompt adherence", "number", None, help="UniMate's cfg, 3 by default"),
        ParamSpec("text_loop", "Loop the described motion", "choice", "yes", ["yes", "no"]),
        ParamSpec("text_annotation", "Joint labels (JSON)", "textarea", None,
                  help="a reviewed annotation.json, when UniMate read the joints wrong"),
        ParamSpec("force", "Run on four legs", "choice", "no", ["no", "yes"],
                  help="UniMate was measured unusable for quadruped walking"),
        ParamSpec("web_copy", "Compressed web copy", "choice", "no", ["no", "yes"]),
        ParamSpec("engine", "Engine", "choice", "godot", ["godot", "unreal", "unity", "generic"]),
    ],
    build=_animate_3d_stages, main_artifact="animate:mesh", follow_validate=True)


def _market_listing(state: RunState, ctx: StageContext) -> StageOutput:
    """What is about to be downloaded, for the person to read. Nothing of the model is fetched."""
    try:
        listing = market.info(ctx.params["source"], ctx.params["model_id"])
    except (OSError, ValueError) as e:
        raise StageFailed(str(e)) from None
    out = ctx.work_dir / "listing.json"
    write_json(out, listing)
    return StageOutput({"listing": out}, kinds={"listing": "data.json"}, metadata=listing)


def _market_download(state: RunState, ctx: StageContext) -> StageOutput:
    listing = read_json(ctx.inputs["listing"])
    out = ctx.work_dir / "mesh.glb"
    try:
        # This stage runs only past its approval gate, so the licence in the listing is accepted.
        model = market.download(listing["source"], listing["id"], ctx.work_dir / "files",
                                accepted=listing.get("licence"))
        outputs.to_glb(model, out, ctx.work_dir)
    except (OSError, ValueError) as e:
        raise StageFailed(str(e)) from None
    finally:
        shutil.rmtree(ctx.work_dir / "files", ignore_errors=True)
    return StageOutput({"mesh": out}, kinds={"mesh": "mesh.glb"}, licences=[market.licence(listing)])


def _market_stages(p: dict) -> list[Stage]:
    params = {"source": _required(p, "source", "sketchfab or polypizza"),
              "model_id": _required(p, "model_id", "a model's id, from a search")}
    engine = engines.get(p.get("engine") or "godot")
    return [Stage("listing", builtin=_market_listing, title="Read the listing", params=params),
            # "before": the person sees the name, author, licence and size, then decides.
            Stage("download", builtin=_market_download, title="Download the model", approval="before",
                  inputs={"listing": "listing:listing"}, marks="generated"),
            *_report_stages(p, "download:mesh"),
            *engines.engine_tail_stages(engine, p, "download:mesh", engine_marks="engine-verified")]


_ENGINE = ParamSpec("engine", "Engine", "choice", "godot", ["godot", "unreal", "unity", "generic"])
MARKET_3D = Pipeline(
    id="market-3d", title="Model from Sketchfab or Poly Pizza", category="prop",
    description="Download a model from a marketplace, after you have seen who made it and its licence.",
    params=[ParamSpec("source", "Marketplace", "choice", "sketchfab", list(market.SOURCES), required=True),
            ParamSpec("model_id", "Model id", "text", None, required=True), _ENGINE],
    build=_market_stages, main_artifact="download:mesh")
COPY_3D = Pipeline(
    id="copy-3d", title="Bring in a model", category="prop",
    description="An existing model file (GLB, glTF, FBX, OBJ, STL, blend), or a copy of another asset's version, as it is.",
    params=[ParamSpec("path", "Model file", "file", None), ParamSpec("from_asset", "From asset", "text", None),
            ParamSpec("from_version", "From version", "text", None), _ENGINE],
    build=_copy_stages, main_artifact="source:mesh")
FINISHES_3D = Pipeline(
    id="finishes-3d", title="Add finishes", category="prop",
    description="Colour variants inside one GLB (KHR_materials_variants). No script runs.",
    params=[ParamSpec("change_version", "Version", "text", None, required=True),
            ParamSpec("finishes", "Finishes (JSON)", "textarea", None, required=True,
                      help='[{"name": "Red", "materials": {"Paint": [0.8, 0.1, 0.1]}}]'), _ENGINE],
    build=_finish_stages, main_artifact="finishes:mesh")

# Audio has its own file; it uses _licences_md from here when it packages.
from tools.core.audio_pipelines import MUSIC, SFX  # noqa: E402
from tools.core.surface_pipelines import TEXTURE_PBR, TILESET_2D  # noqa: E402

PIPELINES: dict[str, Pipeline] = {p.id: p for p in (PROP_3D, PROP_3D_FROM_BRIEF, PROP_SHEET_3D, CHARACTER_3D,
                                                    SPRITE_2D, TILESET_2D, TEXTURE_PBR, MUSIC, SFX, ANIMATE_3D,
                                                    CHANGE_3D, CREATE_3D,
                                                    COPY_3D, FINISHES_3D, MARKET_3D)}


def get(pipeline_id: str) -> Pipeline:
    try:
        return PIPELINES[pipeline_id]
    except KeyError:
        raise KeyError(f"no pipeline {pipeline_id!r}; known: {', '.join(PIPELINES)}") from None


__all__ = ["PIPELINES", "get", "StageFailed", "Path"]
