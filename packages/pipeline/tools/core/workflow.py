"""`apollo.workflow/1`: a pipeline written as a JSON graph of nodes and typed connections.

A workflow compiles to an ordinary `Pipeline`, so the engine gives it the same locks, approvals,
resume and licence records as a built-in one. The built-in pipelines stay in Python, because their
stages depend on their parameters; `export` writes down the graph one of them builds for a given
set of parameters.

What changes from run to run is declared under `inputs`, and a node's parameter takes one with
`{"input": name}`. An input without a `default` has to be given.

A workflow can read any file its nodes name, so only the command line runs a file. A version keeps
its workflow in its record, which is what `resume` and a run from a stage read.
"""

from __future__ import annotations

import copy
import json
import random
import re
import struct
from datetime import datetime
from urllib.parse import unquote
from dataclasses import dataclass, field, replace
from pathlib import Path

from tools.core import build_scripts, engines, market
from tools.core import nodes as nodepacks
from tools.core.nodes import grouping
from tools.core.pipeline import Pipeline, PlanError, Stage
from tools.core.licensing import CLASSIFICATIONS
from tools.core.providers import default_registry
from tools.core.pipelines import (SCRIPT_LIMIT, _animation_parts, _bind_parts, _change_base, _change_script, _copy_model,
                                  _face_front, _finish_model, _graft_base, _joint_base, _keep_rig, _market_download,
                                  _market_listing, _move_joints,
                                  _reuse_version, _skin_base, _skin_rig, _package_sheet, _package_sprites, _part_drawing, _parts_base, _rigged_version,
                                  _sprite_preview, _unity_bone_names, _validate_character, _validate_prop,
                                  _validate_sheet, _validate_sprites, get as builtin_pipeline)
# After `pipelines`, which these two and it import each other through.
from tools.core import audio_pipelines as audio, surface_pipelines as surfaces
from tools.core.providers.blender import RECIPES
from tools.core.providers.sfx_synth import PRESETS
from tools.core.providers.importer import MODELS
from tools.core.storage import FileLock, Locked, slug

SCHEMA = "apollo.workflow/1"
PREFIX = "workflow-"
ENGINE_EXPORT = "engine.export"

_ID = re.compile(r"^[a-z0-9][a-z0-9_.-]{0,63}$")
_WORKFLOW_ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,54}$")
# Stage ids the engine or the package step give a meaning of their own.
_BUILD_ID = re.compile(r"build(-[0-9]+)?")
_RESERVED = ("request", "engine-import", "engine-check", "package", "web", "lods")
APPROVALS = ("none", "before", "after")
_INPUT_NAME = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
# Run parameters that mean something of their own.
_TAKEN = ("engine", "name", "seed", "change_version")
# What a file is declared to be. It speaks for that file, not for another given in its place.
_DECLARED = {"licence": "unknown", "licence_note": ""}


@dataclass(frozen=True)
class NodeType:
    capability: str | None = None           # None: built into Apollo
    provider: str | None = None
    inputs: dict[str, str] = field(default_factory=dict)          # port -> type
    optional_inputs: tuple[str, ...] = ()
    outputs: dict[str, tuple[str, str]] = field(default_factory=dict)   # port -> (type, artifact)
    params: dict[str, type] = field(default_factory=dict)         # name -> str, int, float or bool
    defaults: dict[str, object] = field(default_factory=dict)
    required: tuple[str, ...] = ()
    title: str = ""
    marks: str | None = None
    timeout_s: float | None = None
    optional: bool = False
    builtin: object = None                  # the function that does it, when Apollo does
    many: dict[str, tuple[str, str]] = field(default_factory=dict)   # port prefix -> (type, suffix pattern)
    gates: tuple[str, ...] = APPROVALS
    fixed: dict[str, object] = field(default_factory=dict)     # settings a workflow cannot change
    # A custom node's: its pack, and what its class says about its settings.
    pack: str = ""
    choices: dict[str, tuple] = field(default_factory=dict)
    limits: dict[str, tuple] = field(default_factory=dict)
    lines: tuple[str, ...] = ()

    def takes(self, port: str) -> str | None:
        """The type an input port takes ("a|b": either), or None when there is no such port."""
        if port in self.inputs:
            return self.inputs[port]
        return next((kind for prefix, (kind, suffix) in self.many.items()
                     if port.startswith(prefix) and re.fullmatch(suffix, port[len(prefix):])), None)


_IMPORT = {"path": str, "licence": str, "licence_note": str}

NODE_TYPES: dict[str, NodeType] = {
    "file.picture": NodeType("source.import", "file-import", outputs={"image": ("image", "source")},
                             params=_IMPORT, required=("path",), title="Picture from a file"),
    "file.mesh": NodeType("source.import", "file-import", outputs={"mesh": ("mesh", "source")},
                          params=_IMPORT, required=("path",), title="Model from a file", marks="generated"),
    "image.generate": NodeType("image.generate", "mflux-flux2", outputs={"image": ("image", "image")},
                               params={"prompt": str, "seed": int, "width": int, "height": int, "steps": int},
                               required=("prompt",), title="Draw a picture", marks="generated", timeout_s=1800),
    "image.remove-background": NodeType("image.remove-background", "birefnet", inputs={"image": "image"},
                                        outputs={"image": ("image", "image")}, title="Remove the background"),
    "mesh.from-image": NodeType("mesh.generate.from-image", "pixal3d", inputs={"image": "image"},
                                outputs={"mesh": ("mesh", "mesh"), "raw": ("mesh", "raw"),
                                         "cameras": ("json", "cameras"), "picture": ("image", "picture")},
                                params={"seed": int}, title="Make the mesh", marks="generated"),
    "mesh.paint-from-photo": NodeType("mesh.paint-from-photo", "pixel-match",
                                      inputs={"mesh": "mesh", "cameras": "json", "picture": "image"},
                                      outputs={"mesh": ("mesh", "mesh")}, title="Paint from the picture",
                                      marks="generated", timeout_s=1800),
    "mesh.procedural": NodeType("mesh.generate.procedural", "blender-procedural",
                                outputs={"mesh": ("mesh", "mesh"), "report": ("report", "report")},
                                params={"recipe": str, "seed": int, "height_m": float, "name": str},
                                defaults={"recipe": "crate", "height_m": 1.0}, title="Make the mesh",
                                marks="generated"),
    "mesh.inspect": NodeType("mesh.inspect", "gltf-inspect", inputs={"mesh": "mesh"},
                             outputs={"report": ("report", "report")}, title="Measure the mesh", timeout_s=300),
    "mesh.process": NodeType("mesh.process", "blender-process", inputs={"mesh": "mesh"},
                             outputs={"mesh": ("mesh", "mesh"), "report": ("report", "report")},
                             params={"cleanup": str, "max_triangles": int, "target_height_m": float, "join": bool,
                                     "make_uvs": bool, "upright": bool, "texture_format": str,
                                     "max_texture_px": int},
                             defaults={"cleanup": "auto", "max_triangles": 20000, "join": True, "make_uvs": True,
                                       "upright": False, "texture_format": "keep", "max_texture_px": 2048},
                             title="Clean up for a game engine", marks="processed", timeout_s=1800),
    "mesh.preview": NodeType("render.preview.png", "blender-thumbnail", inputs={"mesh": "mesh"},
                             outputs={"png": ("image", "png")}, params={"size": int}, defaults={"size": 512},
                             title="Preview thumbnail", timeout_s=600, optional=True),
    "check.prop": NodeType(inputs={"mesh": "mesh", "processing": "report"}, optional_inputs=("processing",),
                           outputs={"report": ("report", "report")},
                           params={"max_triangles": int, "target_height_m": float, "max_texture_px": int},
                           defaults={"max_triangles": 20000, "max_texture_px": 2048},
                           title="Validate (prop-3d profile)", marks="validated", builtin=_validate_prop),
    ENGINE_EXPORT: NodeType(inputs={"mesh": "mesh"}, gates=("none", "before")),
}

_NUMBERED = r"\d+"
_PICTURES = {"image_": ("image", _NUMBERED)}


def _picture_type(capability: str, provider: str, title: str, outputs: dict, **more) -> NodeType:
    return NodeType(capability, provider, outputs=outputs, title=title, **more)


def _own(builtin, title: str, **more) -> NodeType:
    return NodeType(builtin=builtin, title=title, **more)


def _export(builtin, title: str, inputs: dict) -> NodeType:
    return NodeType(builtin=builtin, title=title, inputs=inputs, marks="exported", gates=("none", "before"))


_SFX_PARAMS = {"seed": int, "seed_offset": int}
_PROCESS = {"trim": bool, "one_shot": bool, "loop": bool, "composed": bool, "bpm": int, "loop_seconds": float,
            "target_lufs": float}
_MATERIAL = {"size": int, "seamless": bool, "normal_strength": float, "roughness": float, "metallic": float}
_SPRITES = {"transparent": bool, "split": bool, "size": int, "pixel": bool, "colours": int, "padding": int,
            "square": bool, "svg": bool, "block": float, "lattice": int}
_MAPS = ("albedo", "height", "normal", "roughness")

NODE_TYPES["image.generate"].params.update(frame=str, seed_offset=int)
NODE_TYPES.update({
    # 2D
    "image.pixelize": _picture_type(
        "image.pixelize", "mflux-pixelize", "Redraw as pixel art", {"image": ("image", "image")},
        inputs={"image": "image"}, params={"canvas": int, "seed": int, "seed_offset": int},
        defaults={"canvas": 64}, marks="generated", timeout_s=1800),
    "image.part": _picture_type(
        "image.part", "mflux-part", "Draw one part", {"image": ("image", "image")}, inputs={"image": "image"},
        params={"what": str, "seed": int, "seed_offset": int}, required=("what",), marks="generated",
        timeout_s=1800),
    "image.place-parts": _picture_type(
        "image.place-parts", "place-parts", "Put the parts in place", {"placement": ("placement", "placement")},
        inputs={"reference": "image"}, many={"part_": ("image", r"[a-z0-9_-]+")}, params={"parts": list},
        required=("parts",), marks="processed", timeout_s=1800),
    "image.sprites": _picture_type(
        "image.sprites", "sprite-process", "Make the sprites",
        {"atlas": ("image", "atlas"), "atlas_map": ("json", "atlas_map"), "report": ("sprite-report", "report")},
        inputs={"placement": "placement"}, optional_inputs=("placement",), many=_PICTURES, params=_SPRITES,
        defaults={"transparent": True, "split": False, "size": None, "pixel": False, "colours": None, "padding": 2,
                  "square": False, "svg": False, "block": None, "lattice": None},
        marks="processed", timeout_s=900),
    "image.tiles": _picture_type(
        "image.tiles", "2d", "Make the tileset",
        {"atlas": ("image", "atlas"), "resource": ("resource", "resource"), "layout": ("tileset", "layout")},
        many=_PICTURES, params={"tile_size": int, "cell_size": int, "pixel": bool, "seamless": bool},
        defaults={"tile_size": 64, "cell_size": None, "pixel": False, "seamless": True}, marks="processed"),
    "image.material": _picture_type(
        "image.material", "2d", "Make the maps",
        {**{m: ("image", m) for m in _MAPS}, "resource": ("resource", "resource"),
         "layout": ("material", "layout")},
        inputs={"image": "image"}, params=_MATERIAL,
        defaults={"size": 1024, "seamless": True, "normal_strength": 1.0, "roughness": 0.8, "metallic": 0.0},
        marks="processed"),
    "version.picture": _own(_parts_base, "Take the picture of a version", outputs={"image": ("image", "picture")},
                            params={"version": str}, required=("version",), marks="generated"),
    "version.part": _own(None, "Take a part of a version", outputs={"image": ("image", "image")},
                         params={"version": str, "part": str}, required=("version", "part"), marks="generated"),
    "preview.picture": _own(_sprite_preview, "Preview", inputs={"image": "image"},
                            outputs={"png": ("image", "png")}),
    "godot.load-resource": NodeType(
        "engine.import-check.godot-resource", "godot-import", title="Load it in Godot",
        inputs={"resource": "resource", **{port: "image" for port in ("atlas", *_MAPS)}},
        optional_inputs=("atlas", *_MAPS), outputs={"report": ("godot-report", "report")},
        timeout_s=900, optional=True),
    "check.godot-resource": _own(
        surfaces._engine_verdict, "Check the Godot load",
        inputs={"engine": "godot-report", "layout": "tileset|material"},
        outputs={"report": ("report", "report")}, marks="engine-verified", optional=True),
    "check.tileset": _own(surfaces._check_tiles, "Check the tiles", inputs={"layout": "tileset"},
                          outputs={"report": ("surface-check", "report")}, marks="validated"),
    "check.material": _own(surfaces._check_maps, "Check the maps", inputs={"layout": "material"},
                           outputs={"report": ("surface-check", "report")}, marks="validated"),
    "check.sprites": _own(_validate_sprites, "Check the sprites", inputs={"report": "sprite-report"},
                          outputs={"report": ("sprite-check", "report")}, params={"colours": int, "transparent": bool},
                          defaults={"colours": None, "transparent": True}, marks="validated"),
    "export.surface": _export(surfaces._package, "Package", {"report": "surface-check",
                                                             "layout": "tileset|material"}),
    "export.sprites": _export(_package_sprites, "Package the sprites", {"report": "sprite-check", "atlas": "image"}),
    # Audio
    "file.audio": NodeType("source.import", "file-import", outputs={"audio": ("audio", "source")}, params=_IMPORT,
                           required=("path",), title="Sound from a file", marks="generated"),
    "audio.music": NodeType(
        "audio.generate.music", "ace-step", outputs={"audio": ("audio", "audio")},
        params={"prompt": str, "lyrics": str, "duration": float, "seed": int, "bpm": int, "key": str,
                "planning": bool, "seed_offset": int},
        defaults={"lyrics": "", "duration": 60.0, "bpm": None, "key": "", "planning": False},
        required=("prompt",), title="Make the music", marks="generated", timeout_s=3600),
    "audio.sfx-preset": NodeType(
        "audio.generate.sfx", "sfx-synth", outputs={"audio": ("audio", "audio")},
        params={"preset": str, **_SFX_PARAMS}, defaults={"preset": "click"}, title="Make the sound",
        marks="generated", timeout_s=3600),
    "audio.sfx": NodeType(
        "audio.generate.sfx", "moss-sfx", outputs={"audio": ("audio", "audio")},
        params={"prompt": str, "seconds": float, "steps": int, **_SFX_PARAMS},
        defaults={"seconds": 5.0, "steps": 100}, required=("prompt",), title="Make the sound", marks="generated",
        timeout_s=3600),
    "audio.process": NodeType(
        "audio.process", "ffmpeg-audio", inputs={"audio": "audio"},
        outputs={"audio": ("audio", "audio"), "ogg": ("audio", "ogg"), "report": ("report", "report")},
        params=_PROCESS, defaults={"trim": True}, title="Trim and set the loudness",
        marks="processed", timeout_s=900),
    "check.audio": _own(audio._validate_audio, "Check the audio", many={"audio_": ("audio", _NUMBERED)},
                        outputs={"report": ("audio-check", "report")},
                        params={"target_lufs": float, "one_shot": bool},
                        defaults={"target_lufs": -24.0, "one_shot": False}, marks="validated"),
    "export.audio": _export(audio._package_audio, "Package the audio", {"report": "audio-check"}),
})
_LODS = ("lod1", "lod2", "lod3")
_PACKED = {**{n: "lod" for n in _LODS}, **{port: "web-mesh" for port in ("web", *(f"web_{n}" for n in _LODS))}}
_SEEDED = {"seed": int, "seed_offset": int}
_SHEET = {"max_triangles": int, "target_height_m": float, "lods": int, "max_texture_px": int, "upright": bool,
          "texture_format": str, "cleanup": str, "lod_bake": bool, "web_copy": bool}


def _redraw(capability: str, title: str, **more) -> NodeType:
    """A picture drawn from a picture."""
    return NodeType(capability, "flux2-back-view", inputs={"image": "image", **more.pop("inputs", {})},
                    outputs={"image": ("image", "image")}, params={**more.pop("params", {}), **_SEEDED},
                    title=title, marks="generated", timeout_s=1800, **more)


NODE_TYPES[ENGINE_EXPORT].inputs.update(_PACKED)
NODE_TYPES[ENGINE_EXPORT] = replace(NODE_TYPES[ENGINE_EXPORT], optional_inputs=tuple(_PACKED))
NODE_TYPES["mesh.paint-from-photo"].inputs["picture_back"] = "image"
NODE_TYPES["mesh.paint-from-photo"] = replace(NODE_TYPES["mesh.paint-from-photo"], optional_inputs=("picture_back",))
NODE_TYPES.update({
    # Props
    "file.mask": NodeType("source.import", "file-import", outputs={"mask": ("mask", "source")}, params={"path": str},
                          required=("path",), title="Brush mask from a file",
                          fixed={"licence": "not-applicable", "licence_note": "brush mask", "made_in_apollo": True}),
    "image.brush": _redraw("image.brush", "Brush the picture", inputs={"mask": "mask"},
                           params={"instruction": str}, required=("instruction",)),
    "image.draw-front": _redraw("image.draw-front", "Draw the front"),
    "image.draw-back": _redraw("image.draw-back", "Draw the back"),
    "image.draw-side": _redraw("image.draw-side", "Draw the side"),
    "mesh.from-views": NodeType(
        "mesh.generate.from-views", "pixal3d", inputs={p: "image" for p in ("image", "back", "right", "left")},
        optional_inputs=("right", "left"),
        outputs={"mesh": ("mesh", "mesh"), "raw": ("mesh", "raw"), "cameras": ("json", "cameras"),
                 "picture": ("image", "picture"), "picture_back": ("image", "picture_back")},
        params=_SEEDED, title="Make the mesh", marks="generated"),
    "mesh.kiln": NodeType("mesh.compile.from-text", "kiln3d", outputs={"mesh": ("mesh", "mesh")},
                          params={"name": str, "template": str, "style": str, "source": str, **_SEEDED},
                          defaults={"template": "bean", "style": None}, title="Make the mesh", marks="generated"),
    "mesh.addon": NodeType("mesh.generate.addon", "addon", outputs={"mesh": ("mesh", "mesh")},
                           params={"addon": str, "tool": str, "inputs": str, **_SEEDED}, defaults={"inputs": ""},
                           required=("addon", "tool"), title="Make the mesh", marks="generated"),
    "mesh.lod": NodeType(
        "mesh.lod", "blender-lod", inputs={"mesh": "mesh"}, outputs={n: ("lod", n) for n in _LODS},
        params={"levels": int, "bake": bool, "max_texture_px": int},
        defaults={"levels": 2, "bake": True, "max_texture_px": 2048}, title="Levels of detail", timeout_s=1800),
    "mesh.compress": NodeType(
        "mesh.compress", "gltfpack", inputs={"mesh": "mesh", **{n: "lod" for n in _LODS}}, optional_inputs=_LODS,
        outputs={port: ("web-mesh", port) for port in ("mesh", *_LODS)}, title="Compressed copies for the web",
        timeout_s=900),
    "mesh.split-props": NodeType(
        "mesh.split-props", "blender-props", inputs={"mesh": "mesh"},
        outputs={"prop_01": ("sheet-prop", "prop_01"), "report": ("sheet-report", "report")}, params=_SHEET,
        defaults={"max_triangles": 5000, "target_height_m": None, "lods": 2, "max_texture_px": 2048, "upright": True,
                  "texture_format": "keep", "cleanup": "auto", "lod_bake": True, "web_copy": False},
        title="Split into props", marks="processed", timeout_s=3600),
    "check.sheet": _own(_validate_sheet, "Validate each prop", inputs={"report": "sheet-report"},
                        outputs={"report": ("sheet-check", "report")},
                        params={"max_triangles": int, "max_texture_px": int},
                        defaults={"max_triangles": 5000, "max_texture_px": 2048}, marks="validated"),
    "export.sheet": _export(_package_sheet, "Package the props", {"report": "sheet-check"}),
})
_RIGGED = {"mesh": ("mesh", "mesh"), "report": ("report", "report")}
# What `version.graft-parts` hands to `mesh.graft-head`: port -> type.
_GRAFT = {"body": "mesh", "rig": "mesh", "cutout": "image", "head": "mesh", "head_cutout": "image",
          "crop": "crop-report"}


def _rig_step(builtin, title: str, **more) -> NodeType:
    """A built-in step that hands on a mesh."""
    return _own(builtin, title, **{"outputs": {"mesh": ("mesh", "mesh")}, "marks": "processed", **more})


def _motion(capability: str, provider: str, title: str, params: dict, defaults: dict, **more) -> NodeType:
    return NodeType(capability, provider, inputs={"mesh": "mesh"}, outputs=dict(_RIGGED), params=params,
                    defaults=defaults, title=title, **{"marks": "processed", "timeout_s": 1800, **more})


NODE_TYPES.update({
    # Characters
    "version.model": _rig_step(_rigged_version, "Take the model of a version",
                               params={"version": str, "rigged": str}, required=("version",), marks="generated"),
    "version.rig": _rig_step(_joint_base, "Take the rig of a version", outputs=dict(_RIGGED),
                             params={"version": str}, required=("version",)),
    "version.graft-parts": _rig_step(
        _graft_base, "Take the body and head of a version",
        outputs={port: (kind, port) for port, kind in _GRAFT.items()},
        params={"version": str}, required=("version",), marks="generated"),
    "image.head-crop": NodeType(
        "image.head-crop", "head-crop", inputs={"body": "mesh", "rig": "mesh", "cutout": "image"},
        outputs={"image": ("image", "image"), "report": ("crop-report", "report")},
        title="Crop and upscale the head", marks="generated", timeout_s=900),
    "mesh.graft-head": NodeType(
        "mesh.graft-head", "head-graft", inputs=dict(_GRAFT), outputs=dict(_RIGGED), params={"neck_cut": float},
        title="Put the new head on the body", marks="generated", timeout_s=900),
    "mesh.turn": _rig_step(_face_front, "Turn it to face forward", inputs={"mesh": "mesh"},
                           params={"degrees": float, "square": bool}, defaults={"degrees": 0, "square": False},
                           marks="generated"),
    "mesh.rig": _motion(
        "mesh.rig", "blender-rigify", "Rig the character",
        {"target_height_m": float, "skin": bool, "body": str, "allow_missing": str, "lids": str, "ears": str},
        {"skin": True}),
    "mesh.bind-parts": _rig_step(_bind_parts, "Fold loose parts into the skin", inputs={"mesh": "mesh"}),
    "rig.move-joints": _rig_step(_move_joints, "Move the joints", inputs={"mesh": "mesh", "report": "report"},
                                 outputs=dict(_RIGGED), params={"joints": str}, required=("joints",)),
    "rig.animate": _motion(
        "mesh.animate", "kiln-motions", "Play preset motions",
        {"motions": str, "speed": float, "take": str, "loop": str, "no_fix": str, "stiff_fingers": str,
         "calm": str, "blink": str},
        {"speed": 1.0, "take": "A", "loop": "yes", "no_fix": "", "stiff_fingers": "no", "calm": "no", "blink": "no"},
        required=("motions",)),
    "rig.animate-quadruped": _motion(
        "mesh.animate.quadruped", "kiln-quadruped", "Walk and idle cycles",
        {"motions": str, "period": int, "stride": float, "crouch": float, "lid_blink": str},
        {"motions": "walk,idle"}),
    "rig.animate-text": _motion(
        "mesh.animate.text", "unimate", "Motion from the description",
        {"prompts": str, "reps": int, "take": int, "seed": int, "cfg": float, "loop": str, "annotation": str,
         "force": str},
        {"reps": 4, "take": 1, "loop": "yes", "annotation": "", "force": "no"},
        required=("prompts",), marks="generated", timeout_s=7200),
    "rig.unity-names": _rig_step(_unity_bone_names, "Unity Humanoid bone names", inputs={"mesh": "mesh"}),
    "check.character": _own(
        _validate_character, "Validate (character-3d profile)", inputs={"mesh": "mesh", "processing": "report"},
        optional_inputs=("processing",), outputs={"report": ("report", "report")},
        params={"max_triangles": int, "target_height_m": float, "max_texture_px": int},
        defaults={"max_texture_px": 2048}, marks="validated"),
})
# What a skin starts from, by port: the type of each artifact of the version.
_SKIN_BASE = {"mesh": "mesh", "report": "report", "final": "mesh", "final_report": "report", "shape": "shape",
              "shape_info": "report", "input": "image", "input_back": "image"}

NODE_TYPES.update({
    # Changes to an earlier version
    "version.edit": _rig_step(_change_base, "Take the model of a version to change", params={"version": str},
                              required=("version",), marks="generated"),
    "text.script": _own(_change_script, "Save the change script", outputs={"script": ("script", "script")},
                        params={"script": str}, required=("script",), marks="generated", gates=("none",)),
    "mesh.change": NodeType(
        "mesh.script", "blender-script", inputs={"mesh": "mesh", "script": "script"}, optional_inputs=("mesh",),
        outputs=dict(_RIGGED), params={"textures": str}, defaults={"textures": ""},
        title="Run the change script", marks="processed", timeout_s=900, gates=("before",)),
    "mesh.build": NodeType(
        "mesh.build", "blender-build", inputs={"scene": "blend", "mesh": "mesh"},
        optional_inputs=("scene", "mesh"),
        outputs={"scene": ("blend", "scene"), "mesh": ("mesh", "mesh"), "report": ("report", "report")},
        params={"script": str}, required=("script",), title="Build script", marks="generated",
        timeout_s=1800, gates=("before",)),
    "rig.still-there": _own(_keep_rig, "Bones and motions are still there",
                            inputs={"before": "mesh", "after": "mesh"}),
    "mesh.copy": _own(_copy_model, "Copy the model",
                      outputs={"mesh": ("mesh", "mesh"), "before": ("mesh", "before")},
                      params={"path": str, "from_asset": str, "from_version": str, "base_version": str},
                      marks="generated"),
    "mesh.finishes": _rig_step(_finish_model, "Add the finishes", inputs={"mesh": "mesh"},
                               params={"finishes": str}, required=("finishes",)),
    "check.model": _own(
        _validate_prop, "Check the model", inputs={"mesh": "mesh"}, outputs={"report": ("report", "report")},
        params={"max_triangles": int, "max_texture_px": int}, defaults={"max_texture_px": 2048},
        fixed={"report_only": True}, marks="validated"),
    # Spot fix
    "version.spot-base": _own(
        _reuse_version, "Take the mesh of a version",
        outputs={"mesh": ("mesh", "mesh"), "report": ("report", "report"), "views": ("views", "views")},
        params={"version": str}, required=("version",), marks="generated"),
    "mesh.fix-spot": NodeType(
        "mesh.patch-spot", "spot-fix", inputs={"mesh": "mesh", "report": "report", "views": "views"},
        outputs=dict(_RIGGED), params={"spots": str}, required=("spots",), title="Spot fix", marks="processed",
        timeout_s=1800),
    # Skins
    "version.skin-base": _own(
        _skin_base, "Take the model of a version to repaint",
        outputs={port: (kind, port) for port, kind in _SKIN_BASE.items()},
        params={"version": str, "back": bool}, defaults={"back": False}, required=("version",), marks="generated"),
    "image.recolour": _redraw("image.recolour", "Repaint the picture", params={"instruction": str, "side": str},
                              required=("instruction",)),
    "mesh.repaint": NodeType(
        "mesh.repaint.shape", "pixal3d",
        inputs={"image": "image", "back": "image", "original": "image", "original_back": "image",
                "shape": "shape", "shape_info": "report"},
        optional_inputs=("back", "original_back"),
        outputs={"mesh": ("mesh", "mesh"), "raw": ("mesh", "raw"), "cameras": ("json", "cameras"),
                 "picture": ("image", "picture"), "picture_back": ("image", "picture_back")},
        params=_SEEDED, title="Paint the saved shape", marks="generated"),
    "mesh.bake-paint": NodeType(
        "mesh.bake-paint", "blender-repaint", inputs={"mesh": "mesh", "report": "report", "paint": "mesh"},
        outputs={**_RIGGED, "colour": ("image", "colour"), "orm": ("image", "orm")}, title="Bake the new paint",
        marks="processed", timeout_s=1800),
    "rig.repaint": _rig_step(
        _skin_rig, "Put the paint on the rigged model",
        inputs={"final": "mesh", "report": "report", "colour": "image", "orm": "image"},
        optional_inputs=("colour", "orm"), outputs=dict(_RIGGED)),
})
NODE_TYPES.update({
    # Marketplaces
    "market.listing": _own(_market_listing, "Read the listing", outputs={"listing": ("listing", "listing")},
                           params={"source": str, "model_id": str}, required=("source", "model_id")),
    "market.download": _own(_market_download, "Download the model", inputs={"listing": "listing"},
                            outputs={"mesh": ("mesh", "mesh")}, marks="generated", gates=("before",)),
})
# The server lets only a person approve the stages named `change` and `download`, and the asset page shows what is being
# approved from the stages named `script` and `listing`. Under another name, none of this would hold.
_NAMED = {"text.script": "script", "mesh.change": "change", "market.listing": "listing",
          "market.download": "download"}
# The step names these two are given by the built-in pipelines, which are otherwise reserved.
_OWN_IDS = {"lods": "mesh.lod", "web": "mesh.compress"}
# A version has one check record and one export folder.
_CHECKS = tuple(t for t in NODE_TYPES if t.startswith("check.") and t != "check.godot-resource")
_EXPORTS = (ENGINE_EXPORT, *(t for t in NODE_TYPES if t.startswith("export.")))


# The values a parameter can take, where there is a fixed list.
_CHOICES = {"recipe": RECIPES, "cleanup": ("auto", "rebuild", "quads", "decimate"),
            "texture_format": ("keep", "webp"), "licence": CLASSIFICATIONS, "preset": PRESETS,
            "body": ("humanoid", "quadruped"), "rigged": ("humanoid", "quadruped")}
# Where a name means something else on one node type than on the others.
_CHOICES_OF = {("market.listing", "source"): market.SOURCES}
_KINDS = {str: "text", int: "number", float: "number", bool: "bool", list: "list"}


CUSTOM = "custom."


def register_packs(packs) -> None:
    """The node types of these packs, `custom.<pack>.<Class>`, in place of any registered before."""
    for name in [n for n in NODE_TYPES if n.startswith(CUSTOM)]:
        del NODE_TYPES[name]
    for pack in packs:
        for node in pack.nodes.values():
            NODE_TYPES[f"{CUSTOM}{pack.name}.{node.name}"] = NodeType(
                "nodes.run", "node-worker", inputs=dict(node.inputs), optional_inputs=node.optional,
                outputs={port: (kind, port) for port, kind in node.outputs}, params=dict(node.params),
                defaults=dict(node.defaults), title=node.title, marks="generated", pack=pack.name,
                choices=node.choices, limits=node.limits, lines=node.lines)


def _is_file(kind: str) -> bool:
    return kind in nodepacks.FILE_TYPES.values()


def load_packs(project: Path | None) -> None:
    """Find the project's node packs and register their node types."""
    nodepacks.load(project)
    register_packs(nodepacks.PACKS.values())


def groups(nodes: dict[str, dict], wires: dict, order: list[str]) -> list[list[str]]:
    """The stages to make, each the nodes it runs (`nodes.grouping`)."""
    def kind(nid: str) -> NodeType:
        return NODE_TYPES[nodes[nid]["type"]]

    try:
        return grouping.groups(order, wires, lambda nid, port: bool(kind(nid).pack) and not _is_file(kind(nid).outputs[port][0]),
                               lambda nid: bool(kind(nid).pack))
    except ValueError as e:
        raise PlanError(str(e)) from None


def _stages_of(nodes: dict[str, dict], wires: dict, order: list[str]) -> dict[str, str]:
    """{node: the id of the stage that runs it}: a group is called after its first node."""
    return {nid: members[0] for members in groups(nodes, wires, order) for nid in members}


# Text settings that can run to several lines: an editor must give them a field that keeps the breaks.
_LINES = ("script", "finishes", "prompt", "prompts", "lyrics", "annotation", "instruction", "inputs")


def node_types() -> dict:
    """What an editor needs to draw each node type and ask for its settings."""
    registry = default_registry()
    return {name: {"title": kind.title or "Export to the engine", "inputs": kind.inputs,
                   # What can do this node's work, its usual one first.
                   "providers": sorted((p.id for p in registry.for_capability(kind.capability)),
                                       key=lambda p: p != kind.provider) if kind.capability else [],
                   "optional_inputs": list(kind.optional_inputs),
                   # Ports there can be any number of: `image_1`, or `part_` with a name of `parts`.
                   "many": {prefix: {"type": made, "numbered": suffix == _NUMBERED}
                            for prefix, (made, suffix) in kind.many.items()},
                   "outputs": {port: made for port, (made, _) in kind.outputs.items()},
                   "params": {p: {"kind": _KINDS[t],
                                  "choices": list(kind.choices.get(p, ()) if kind.pack
                                                  else _CHOICES_OF.get((name, p), _CHOICES.get(p, ()))),
                                  "default": kind.defaults.get(p), "required": p in kind.required,
                                  "lines": p in (kind.lines if kind.pack else _LINES)}
                              for p, t in kind.params.items()},
                   "approvals": list(kind.gates),
                   # Of each of these a workflow has one; so of the nodes whose name is fixed.
                   "only": "export" if name in _EXPORTS else "check" if name in _CHECKS else _NAMED.get(name)}
            for name, kind in NODE_TYPES.items()}


def _value_ok(value: object, kind: type) -> bool:
    if value is None:
        return True
    if kind is bool or isinstance(value, bool):
        return kind is bool and isinstance(value, bool)
    if kind is float:
        return isinstance(value, (int, float))
    return isinstance(value, kind)


def _input_of(value: object) -> str | None:
    """The input a parameter takes its value from, if it does."""
    if isinstance(value, dict) and set(value) == {"input"} and isinstance(value["input"], str):
        return value["input"]
    return None


def _only(data: dict, known: tuple[str, ...], what: str, problems: list[str]) -> None:
    unknown = sorted(set(data) - set(known))
    if unknown:
        problems.append(f"{what}: {', '.join(unknown)} is not supported")


def _nodes(data: dict, problems: list[str]) -> dict[str, dict]:
    nodes: dict[str, dict] = {}
    exports = checks = 0
    for node in data.get("nodes") or []:
        if not isinstance(node, dict) or not _ID.match(str(node.get("id") or "")):
            problems.append(f"a node needs an id of a-z, 0-9, _ . - (got {node!r:.60})")
            continue
        nid = node["id"]
        _only(node, ("id", "type", "title", "provider", "params", "position", "approval"), f"node {nid}", problems)
        kind = NODE_TYPES.get(str(node.get("type")))
        if kind is None:
            problems.append(f"node {nid}: no node type {node.get('type')!r}; known: {', '.join(NODE_TYPES)}")
            continue
        export = node["type"] in _EXPORTS
        exports += export
        checks += node["type"] in _CHECKS
        if nid in nodes:
            problems.append(f"node id {nid!r} used twice")
        engine_load = node["type"] in ("godot.load-resource", "check.godot-resource")
        if nid in _RESERVED and not (export and nid == "package") and not (engine_load and nid.startswith("engine-")) \
                and _OWN_IDS.get(nid) != node["type"]:
            problems.append(f"node id {nid!r} is reserved")
        nodes[nid] = node
        # Only a person approves a step of these names (`PERSON_STAGES` in the web app).
        if node["type"] == "mesh.build" and not _BUILD_ID.fullmatch(nid):
            problems.append(f"node {nid}: a mesh.build node must be called 'build', 'build-2', …")
        if nid != _NAMED.get(node["type"], nid):
            problems.append(f"node {nid}: a {node['type']} node must be called {_NAMED[node['type']]!r}")
        approval = node.get("approval") or kind.gates[0]
        if approval not in kind.gates:
            problems.append(f"node {nid}: approval cannot be {approval!r}")
        if node.get("provider") and (kind.pack or not kind.capability):
            problems.append(f"node {nid}: {node['type']} has no provider to choose")
        params = node.get("params") or {}
        if not isinstance(params, dict):
            problems.append(f"node {nid}: params must be an object")
            continue
        _only(params, tuple(kind.params), f"node {nid}: params", problems)
        for name, value in params.items():
            if name in kind.params and _input_of(value) is None and not _value_ok(value, kind.params[name]):
                problems.append(f"node {nid}: {name} must be {kind.params[name].__name__}, not {value!r}")
        for name in kind.required:
            if params.get(name) in (None, ""):
                problems.append(f"node {nid}: {name} is required")
    if not nodes:
        problems.append("a workflow needs at least one node")
    if exports > 1:
        problems.append("only one export node is supported")
    if checks > 1:
        problems.append("only one check node is supported")
    return nodes


def input_types(data: dict, nodes: dict[str, dict], problems: list[str]) -> dict[str, type]:
    """What each declared input has to be: the type of the parameters that take it."""
    declared = data.get("inputs") or {}
    if not isinstance(declared, dict):
        problems.append("inputs must be an object")
        return {}
    types: dict[str, type] = {}
    for nid, node in nodes.items():
        params = node.get("params")
        for name, value in params.items() if isinstance(params, dict) else ():
            source, kind = _input_of(value), NODE_TYPES[node["type"]].params.get(name)
            if source is None or kind is None:
                continue
            if source not in declared:
                problems.append(f"node {nid}: {name} takes input {source!r}, which is not declared")
            elif types.setdefault(source, kind) is not kind:
                problems.append(f"input {source!r} feeds both {types[source].__name__} and {kind.__name__}")
    for name, spec in declared.items():
        if not _INPUT_NAME.match(name) or name in _TAKEN:
            problems.append(f"input {name!r}: the name must be a-z, 0-9, _ -, and not {', '.join(_TAKEN)}")
        if not isinstance(spec, dict):
            problems.append(f"input {name!r} must be an object")
            continue
        _only(spec, ("title", "default"), f"input {name!r}", problems)
        if name not in types:
            problems.append(f"input {name!r} is not used by any node")
        elif not _value_ok(spec.get("default"), types[name]):
            problems.append(f"input {name!r}: the default must be {types[name].__name__}")
    return types


def _wires(data: dict, nodes: dict[str, dict], problems: list[str]) -> dict[str, dict[str, tuple[str, str]]]:
    """{target: {target port: (source, source port)}}."""
    wires: dict[str, dict[str, tuple[str, str]]] = {nid: {} for nid in nodes}
    for edge in data.get("edges") or []:
        if not isinstance(edge, dict):
            problems.append(f"an edge must be an object, not {edge!r:.60}")
            continue
        _only(edge, ("id", "source", "sourcePort", "target", "targetPort", "portType"), "an edge", problems)
        ends = [str(edge.get(k)) for k in ("source", "sourcePort", "target", "targetPort")]
        source, out, target, port = ends
        name = f"edge {source}:{out} -> {target}:{port}"
        if source not in nodes or target not in nodes:
            problems.append(f"{name}: no such node")
            continue
        made = NODE_TYPES[nodes[source]["type"]].outputs.get(out)
        takes = NODE_TYPES[nodes[target]["type"]].takes(port)
        if made is None or takes is None:
            problems.append(f"{name}: no such port")
        elif made[0] not in takes.split("|") or edge.get("portType") not in (None, made[0]):
            problems.append(f"{name}: {made[0]} does not fit a {takes} port")
        elif port in wires[target]:
            problems.append(f"{name}: {target}:{port} has two connections")
        else:
            wires[target][port] = (source, out)
    for source, port in (w for ports in wires.values() for w in ports.values()):
        if nodes[source]["type"] == "mesh.copy" and port == "before" \
                and not (nodes[source].get("params") or {}).get("base_version"):
            problems.append(f"node {source}: before needs base_version")
    for nid, node in nodes.items():
        kind = NODE_TYPES[node["type"]]
        for port in kind.inputs:
            if port not in wires[nid] and port not in kind.optional_inputs:
                problems.append(f"node {nid}: nothing is connected to {port}")
        for prefix in kind.many:
            # Sprites are made from pictures, or from parts already placed.
            if not any(p.startswith(prefix) for p in wires[nid]) and "placement" not in wires[nid]:
                problems.append(f"node {nid}: nothing is connected to {prefix}*")
    return wires


def _order(nodes: dict[str, dict], wires: dict, problems: list[str]) -> list[str]:
    """Every node after what feeds it, otherwise as written."""
    order: list[str] = []
    waiting = list(nodes)
    while waiting:
        ready = next((n for n in waiting if all(src in order for src, _ in wires[n].values())), None)
        if ready is None:
            problems.append(f"the connections go in a circle through {', '.join(waiting)}")
            break
        order.append(ready)
        waiting.remove(ready)
    return order


def _check(data: object) -> tuple[dict[str, dict], dict, list[str]]:
    """Nodes by id, their wires and the order they run in. Raises PlanError with every problem."""
    if not isinstance(data, dict) or data.get("schema") != SCHEMA:
        raise PlanError(f"not a workflow: schema must be {SCHEMA!r}")
    problems: list[str] = []
    _only(data, ("schema", "id", "version", "label", "inputs", "nodes", "edges", "main"), "workflow", problems)
    if not _WORKFLOW_ID.match(str(data.get("id") or "")):
        problems.append("id must be a-z, 0-9 and -, at most 55 characters")
    if not isinstance(data.get("nodes", []), list) or not isinstance(data.get("edges", []), list):
        raise PlanError("nodes and edges must be lists")
    nodes = _nodes(data, problems)
    input_types(data, nodes, problems)
    wires = _wires(data, nodes, problems)
    order = _order(nodes, wires, problems) if not problems else []
    main = data.get("main")
    if main is not None and not problems:
        nid, _, port = str(main).partition(":")
        if nid not in nodes or port not in NODE_TYPES[nodes[nid]["type"]].outputs:
            problems.append(f"main {main!r} is not an output of a node")
    if problems:
        raise PlanError("; ".join(problems))
    return nodes, wires, order


def _ref(nodes: dict[str, dict], stage_of: dict[str, str], source: str, port: str) -> str:
    kind = NODE_TYPES[nodes[source]["type"]]
    artifact = kind.outputs[port][1]
    return f"{stage_of[source]}:{source}.{artifact}" if kind.pack else f"{source}:{artifact}"


def _main(data: dict, nodes: dict, wires: dict, order: list[str], stage_of: dict[str, str]) -> str:
    """The version's main file: as named, else the mesh that is exported, else the last mesh made."""
    if data.get("main"):
        nid, port = data["main"].split(":", 1)
        if NODE_TYPES[nodes[nid]["type"]].pack and not _is_file(NODE_TYPES[nodes[nid]["type"]].outputs[port][0]):
            raise PlanError(f"main {data['main']!r} is kept in memory, not a file")
        return _ref(nodes, stage_of, nid, port)
    for nid in order:
        if nodes[nid]["type"] == ENGINE_EXPORT:
            return _ref(nodes, stage_of, *wires[nid]["mesh"])
    outputs = [(n, port, kind) for n in order
               for port, (kind, _) in NODE_TYPES[nodes[n]["type"]].outputs.items()
               if port not in ("raw", "before") and (not NODE_TYPES[nodes[n]["type"]].pack or _is_file(kind))]
    made = [o for o in outputs if not nodes[o[0]]["type"].endswith(".preview")
            and not nodes[o[0]]["type"].startswith("preview.")]
    for wanted in ("mesh", "sheet-prop", "audio", "image"):
        found = [o for o in made if o[2] == wanted]
        if found:    # the first sound or picture out of a node, the last mesh
            node, port, _ = found[-1] if wanted == "mesh" else next(o for o in found if o[0] == found[-1][0])
            return _ref(nodes, stage_of, node, port)
    if not outputs:
        raise PlanError("a workflow needs a node that makes a file")
    node, port, _ = outputs[-1]
    return _ref(nodes, stage_of, node, port)


def _feeding(wires: dict, nid: str) -> set[str]:
    """`nid` and every node it takes something from, directly or not."""
    found, look = set(), [nid]
    while look:
        nid = look.pop()
        if nid not in found:
            found.add(nid)
            look += [source for source, _ in wires[nid].values()]
    return found


def _given(params: dict, name: str, kind: type, spec: dict) -> object:
    """The value of an input for this run, recorded in `params` when it was given."""
    value = params.get(name)
    if value is None or value == "":
        if "default" in spec:
            return spec["default"]
        raise ValueError(f"give {name}" + (f" ({spec['title']})" if spec.get("title") else ""))
    if kind is str and not isinstance(value, str):
        value = json.dumps(value)    # the command line reads `42` as a number
    if not _value_ok(value, kind):
        raise ValueError(f"{name} must be {kind.__name__}, not {value!r}")
    params[name] = value
    return value


def _values(data: dict, node: dict, types: dict[str, type], params: dict) -> dict:
    """A node's parameters for this run."""
    declared = data.get("inputs") or {}
    written = node.get("params") or {}
    values = {}
    for name, value in written.items():
        source = _input_of(value)
        values[name] = value if source is None else _given(params, source, types[source], declared[source])
    path = _input_of(written.get("path"))
    if path and values["path"] != declared[path].get("default"):
        for name, unsaid in _DECLARED.items():
            source = _input_of(written.get(name))
            if source is None or params.get(source) in (None, ""):
                values[name] = unsaid
    return values


def placeholders(data: dict) -> dict:
    """A stand-in for every input that has to be given, to resolve a workflow without running it."""
    nodes, _, _ = _check(data)
    stand_in = {str: "<{}>", int: 1, float: 1.0, bool: False}
    return {name: stand_in[kind].format(name) if kind is str else stand_in[kind]
            for name, kind in input_types(data, nodes, []).items() if "default" not in data["inputs"][name]}


def compile_workflow(data: dict, until: str | None = None) -> Pipeline:
    """The workflow as a pipeline the engine runs. `until` stops at that node: it and what feeds it."""
    nodes, wires, order = _check(data)
    types = input_types(data, nodes, [])
    if until:
        if until not in nodes:
            raise PlanError(f"no node {until!r}; nodes: {', '.join(order)}")
        wanted = _feeding(wires, until)
        order = [n for n in order if n in wanted]
        nodes = {n: nodes[n] for n in order}
        if str(data.get("main") or "").partition(":")[0] not in nodes:
            data = {**data, "main": None}

    # With no mesh in the graph, a picture brought or cut out is what the version is made of.
    flat = not any(kind == "mesh" for n in nodes.values() for kind, _ in NODE_TYPES[n["type"]].outputs.values())

    grafted = {n for graft in order if nodes[graft]["type"] == "mesh.graft-head"
               for n in _feeding(wires, graft) - {graft}}

    def marks(nid: str, kind: NodeType) -> str | None:
        if nid in grafted and kind.marks == "processed":
            return "generated"
        if nid in grafted and any(nodes[source]["type"] == "image.head-crop" for source, _ in wires[nid].values()):
            return "generated"
        if flat and nodes[nid]["type"] in ("file.picture", "image.remove-background"):
            return "generated"
        return kind.marks

    units = groups(nodes, wires, order)
    stage_of = {nid: members[0] for members in units for nid in members}

    def check_settings(nid: str, kind: NodeType, values: dict) -> None:
        for name, value in values.items():
            if name in kind.choices and value not in kind.choices[name]:
                raise ValueError(f"node {nid}: {name} is one of {', '.join(kind.choices[name])}")
            low, high = kind.limits.get(name, (None, None))
            if (low is not None and value < low) or (high is not None and value > high):
                raise ValueError(f"node {nid}: {name} must be from {low} to {high}")

    def worker_stage(members: list[str], seed: int, params: dict) -> Stage:
        """Custom nodes that run together, as one stage."""
        graph, inputs, packs, titles = [], {}, {}, []
        for nid in members:
            node, kind = nodes[nid], NODE_TYPES[nodes[nid]["type"]]
            approval = node.get("approval") or kind.gates[0]
            if approval != "none" and len(members) > 1:
                raise ValueError(f"node {nid}: it shares values in memory with other nodes, so it cannot "
                                 "wait for approval between them")
            values = {**kind.defaults, **{k: v for k, v in _values(data, node, types, params).items() if v is not None}}
            written = node.get("params") or {}
            if "seed" in kind.params and "seed" not in written:
                values["seed"] = seed
            check_settings(nid, kind, values)
            wired = {}
            for port, (source, out) in wires[nid].items():
                if source in members:
                    outputs = list(NODE_TYPES[nodes[source]["type"]].outputs)
                    wired[port] = {"node": source, "output": outputs.index(out)}
                else:
                    name = f"{nid}.{port}"
                    inputs[name] = _ref(nodes, stage_of, source, out)
                    wired[port] = {"input": name}
            pack = nodepacks.PACKS[kind.pack]
            if not nodepacks.approved(pack):
                raise ValueError(f"approve the node pack {pack.name} on the Workflows page before it runs")
            declared = pack.nodes[nodes[nid]["type"].rsplit(".", 1)[1]]
            packs[pack.name] = {"hash": pack.hash, "licence": pack.licence}
            titles.append(str(node.get("title") or kind.title))
            graph.append({"id": nid, "pack": pack.name, "module": declared.module, "class": declared.name,
                          "function": declared.function, "params": values, "inputs": wired,
                          "outputs": [[port, _is_file(made)] for port, (made, _) in kind.outputs.items()],
                          "kinds": {port: made for port, (made, _) in kind.outputs.items() if _is_file(made)}})
        approval = nodes[members[0]].get("approval") if len(members) == 1 else None
        return Stage(members[0], capability="nodes.run", provider="node-worker", inputs=inputs,
                     params={"graph": graph, "packs": packs}, marks="generated",
                     approval=None if approval in (None, "none") else approval, title=", ".join(titles))

    def build(params: dict) -> list[Stage]:
        seed = params.get("seed")
        if seed is None:
            seed = params["seed"] = random.randrange(2 ** 31)    # recorded, so the run can be repeated
        stages: list[Stage] = []
        for members in units:
            nid = members[0]
            node, kind = nodes[nid], NODE_TYPES[nodes[nid]["type"]]
            if kind.pack:
                stages.append(worker_stage(members, int(seed), params))
                continue
            inputs = {port: _ref(nodes, stage_of, *source) for port, source in wires[nid].items()}
            approval = node.get("approval") or kind.gates[0]
            approval = None if approval == "none" else approval
            if node["type"] == ENGINE_EXPORT:
                engine = engines.get(params.get("engine") or "godot")
                stages += engines.engine_tail_stages(
                    engine, params, inputs["mesh"],
                    timeout_s=900 if engine.id in ("godot", "unreal", "unity") else None,
                    engine_marks="engine-verified", approval_before_package=approval == "before",
                    extras={port: ref for port, ref in inputs.items() if port != "mesh"})
                continue
            values = {**kind.defaults, **{k: v for k, v in _values(data, node, types, params).items() if v is not None},
                      **kind.fixed}
            limit = build_scripts.LIMIT if node["type"] == "mesh.build" else SCRIPT_LIMIT
            if len(str(values.get("script") or "")) > limit:
                raise ValueError(f"node {nid}: a script has at most {limit} characters")
            offset = values.pop("seed_offset", 0)
            written = node.get("params") or {}
            # `"seed": null` leaves the tool its own.
            if "seed" in kind.params and not ("seed" in written and written["seed"] is None):
                values.setdefault("seed", int(seed) + offset)
            title = str(node.get("title") or kind.title)
            frame = values.pop("frame", None)
            if frame:
                title = title.replace("{}", values["prompt"][:40])
                values["prompt"] = frame.replace("{}", values["prompt"])
            builtin = kind.builtin
            if node["type"] == "version.part":
                builtin = _part_drawing(values["part"])
            if node["type"] == "image.place-parts":
                values["parts"] = _animation_parts({"parts": values["parts"]})
                unwired = [p["name"] for p in values["parts"] if f"part_{p['name']}" not in inputs]
                if unwired:
                    raise ValueError(f"node {nid}: nothing is connected for {', '.join(unwired)}")
            if node["type"] in ("mesh.procedural", "mesh.kiln"):
                values.setdefault("name", slug(params.get("name") or "prop").replace("-", "_"))
            stages.append(Stage(
                nid, capability=kind.capability,
                provider=node.get("provider") or kind.provider,
                builtin=builtin, inputs=inputs, params=values, timeout_s=kind.timeout_s,
                marks=marks(nid, kind),
                optional=kind.optional, approval=approval, title=title))
        return stages

    label = str(data.get("label") or data["id"])
    return Pipeline(PREFIX + data["id"], label, "workflow", f"Workflow {label}", [], build,
                    _main(data, nodes, wires, order, stage_of), cached=True)


def pipeline_of(record: dict) -> Pipeline:
    """The pipeline a version was made with: its own workflow, or a built-in one."""
    if record.get("workflow"):
        return compile_workflow(record["workflow"], record.get("until"))
    return builtin_pipeline(record["pipeline"])


def scripted(record: dict, asset_dir: Path) -> dict | None:
    """The graph of a model that build scripts made and an import brought in: a node for each
    script, then what the import does with a model. None when no script made it."""
    params = record["params"]
    copied = record["artifacts"].get("source:mesh")
    if record["pipeline"] != "copy-3d" or params.get("from_asset") or not params.get("path") or not copied:
        return None
    path = Path(str(params["path"]))
    handed = ("apollo", "incoming") in zip(path.parts, path.parts[1:])
    made = None
    if handed and record.get("created_at"):
        made = datetime.fromisoformat(record["created_at"].replace("Z", "+00:00")).timestamp() + 1
    history = build_scripts.history(asset_dir, copied.get("sha256", ""), made)
    if history is None:
        return None
    data = export(builtin_pipeline("copy-3d"), dict(params))
    nodes, edges = [], []

    def add(nid: str, kind: str, params: dict, **more) -> str:
        nodes.append({"id": nid, "type": kind, "params": params, **more})
        return nid

    def wire(source: str, out: str, target: str, port: str) -> None:
        edges.append({"id": f"{source}-{target}-{port}", "source": source, "sourcePort": out,
                      "target": target, "targetPort": port})

    start = None if history["start"] == "new" else add("base", "version.edit", {"version": history["start"]})
    last = None
    for n, (title, code) in enumerate(history["steps"], 1):
        step = add("build" if n == 1 else f"build-{n}", "mesh.build", {"script": code}, title=title,
                   approval="before")
        if last:
            wire(last, "scene", step, "scene")
        elif start:
            wire(start, "mesh", step, "mesh")
        last = step
    base = params.get("base_version")
    before = (start if base == history["start"] else add("before", "version.edit", {"version": base})) if base else None
    for edge in data["edges"]:
        if edge["source"] != "source":
            edges.append(edge)
        elif edge["sourcePort"] == "mesh":
            wire(last, "mesh", edge["target"], edge["targetPort"])
        else:
            wire(before, "mesh", edge["target"], edge["targetPort"])
    nodes += [n for n in data["nodes"] if n["id"] != "source"]
    for i, node in enumerate(nodes):
        node["position"] = {"x": 260 * i, "y": 0}
    data.update(nodes=nodes, edges=edges)
    data.pop("inputs", None)       # the file the import asked for is what the scripts make now
    if str(data.get("main", "")).startswith("source:"):
        data["main"] = f"{last}:mesh"
    compile_workflow(data)
    return data


def graph_of(record: dict, asset_dir: Path | None = None) -> dict:
    """The graph a version was made from: its workflow, or what its built-in pipeline builds. Kept
    in the version's record; written again for a version made before that was done."""
    kept = record.get("workflow") or record.get("graph")
    if not kept and asset_dir:
        kept = scripted(record, asset_dir)
    return kept or export(builtin_pipeline(record["pipeline"]), dict(record["params"]))


def editable(record: dict, version_dir: Path) -> dict:
    """A version's graph to change and run again: as it ran, with what was given for the run, its
    seed, and each imported file read from the version's own copy, which outlives the original."""
    data = copy.deepcopy(graph_of(record, version_dir.parent))
    params = record["params"]
    for name, spec in (data.get("inputs") or {}).items():
        if params.get(name) not in (None, ""):
            spec["default"] = params[name]
    for node in data["nodes"]:
        kind = NODE_TYPES[node["type"]]
        written = node.get("params") or {}
        # A node left to the run's seed would take another one in a new workflow.
        if record.get("workflow") and "seed" in kind.params and "seed" not in written and params.get("seed") is not None:
            written["seed"] = int(params["seed"]) + written.pop("seed_offset", 0)
            node["params"] = written
        if "path" not in written:
            continue
        # An import keeps its copy as `source`; a copied model is its `mesh`.
        copied = record["artifacts"].get(f"{node['id']}:{'mesh' if node['type'] == 'mesh.copy' else 'source'}")
        if not copied or not (version_dir / copied["path"]).is_file():
            continue
        path = str((version_dir / copied["path"]).resolve())
        source = _input_of(written["path"])
        if source:
            data["inputs"][source]["default"] = path
        else:
            written["path"] = path
    return data


def run_params(data: dict, carried: dict, given: dict, asset: dict) -> dict:
    """A workflow run's parameters: what names the run, and the workflow's inputs. Its other
    settings are in the file."""
    inputs = data.get("inputs") or {}
    extra = sorted(k for k in given
                   if k not in ("engine", "name", "seed", *inputs) and not k.startswith("provider."))
    if extra:
        takes = f" It takes: {', '.join(inputs)}." if inputs else ""
        raise ValueError(f"{', '.join(extra)}: a workflow's settings are in its file.{takes}")
    carried = dict(carried)
    for node in data.get("nodes") or []:
        written = node.get("params") or {}
        path = _input_of(written.get("path"))
        if path in given and given[path] != carried.get(path):
            for name in _DECLARED:    # said about the earlier file
                carried.pop(_input_of(written.get(name)), None)
    params = {**carried, **given}
    params.setdefault("name", asset["name"])
    params.setdefault("engine", asset.get("engine", "godot"))
    return params


def node_stages(data: dict, nid: str) -> list[str]:
    """The stage ids a node becomes."""
    kind = next((n.get("type") for n in data.get("nodes", []) if n.get("id") == nid), None)
    if kind == ENGINE_EXPORT:
        return ["engine-import", "engine-check", "package"]
    if str(kind).startswith(CUSTOM):
        return [_stages_of(*_check(data))[nid]]
    return [nid]


def last_seed(library, asset_id: str, pipeline_id: str) -> object:
    """The seed of the newest version this workflow made, so that running it again gives the same."""
    for version in reversed(library.get(asset_id)["versions"]):
        try:
            record = library.get_version(asset_id, version)
        except (KeyError, ValueError, OSError):
            continue
        if record.get("pipeline") == pipeline_id and record["params"].get("seed") is not None:
            return record["params"]["seed"]
    return None


# --- which files a run from the web may read ----------------------------------------------------

def _glb_uris(path: Path) -> list[str]:
    """The files a GLB says it needs beside itself."""
    with open(path, "rb") as f:
        head = f.read(20)
        if len(head) < 20 or head[:4] != b"glTF" or head[16:20] != b"JSON":
            raise ValueError(f"{path.name} is not a GLB")
        doc = json.loads(f.read(struct.unpack("<I", head[12:16])[0]).rstrip(b" \x00"))
    return [str(item["uri"]) for key in ("buffers", "images") for item in doc.get(key) or []
            if item.get("uri") and not str(item["uri"]).startswith("data:")]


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
        copied = stage.builtin is _copy_model and not stage.params.get("from_asset") and stage.params.get("path")
        if stage.capability != "source.import" and not copied:
            continue
        path = check(Path(str(stage.params.get("path") or "")), stage.id)
        suffix = path.suffix.lower()
        if suffix in MODELS and suffix != ".glb":
            raise PlanError(f"{stage.id}: a {suffix} file can name files anywhere; "
                            "use a .glb, or run it from the command line")
        if suffix == ".glb" and path.is_file():
            try:
                uris = _glb_uris(path)
            except (ValueError, OSError) as e:
                raise PlanError(f"{stage.id}: {e}") from None
            for uri in uris:
                check(path.parent / unquote(uri), stage.id)


def forget(library, asset_id: str, stage: str) -> int:
    """Stop later runs from reusing what `stage` made so far. No file or result is touched; a
    version that is running is left as it is. Returns how many versions were changed."""
    changed = 0
    for version in library.get(asset_id)["versions"]:
        try:
            with FileLock(library.version_dir(asset_id, version) / ".lock"):
                record = library.get_version(asset_id, version)
                if record["stages"].get(stage, {}).pop("cache", None):
                    library.save_version(record)
                    changed += 1
        except (KeyError, ValueError, OSError, Locked):
            continue
    return changed


# --- the graph a built-in pipeline builds ----------------------------------------------------------

def _type_of(stage: Stage, stages: list[Stage]) -> str | None:
    if stage.builtin:
        if hasattr(stage.builtin, "part"):
            return "version.part"
        # Two node types can be the same step, told apart by a setting one of them fixes.
        found = [(name, kind) for name, kind in NODE_TYPES.items() if kind.builtin is stage.builtin]
        fixed = [name for name, kind in found
                 if kind.fixed and all(stage.params.get(k) == v for k, v in kind.fixed.items())]
        return next(iter(fixed or [name for name, kind in found if not kind.fixed]), None)
    if stage.capability == "source.import":
        if stage.params.get("made_in_apollo"):
            return "file.mask"
        if any(s.capability == "audio.process" and f"{stage.id}:source" in s.inputs.values() for s in stages):
            return "file.audio"
        mesh = Path(str(stage.params.get("path") or "")).suffix.lower() in (*MODELS, "")
        return "file.mesh" if mesh else "file.picture"
    found = [name for name, kind in NODE_TYPES.items() if kind.capability == stage.capability]
    return next((n for n in found if NODE_TYPES[n].provider == stage.provider), found[0] if found else None)


def export(pipeline: Pipeline, params: dict) -> dict:
    """The workflow that builds what `pipeline` builds with `params`. Raises PlanError when a stage
    has no node type yet: a graph with a stage left out would not be the same pipeline."""
    given = dict(params)
    params = dict(params)
    try:
        stages = pipeline.build(params)
    except (ValueError, TypeError, KeyError) as e:
        raise PlanError(str(e.args[0]) if e.args else str(e)) from None
    # Only the engine tail becomes `engine.export`. Its package step names the mesh it packs; a pipeline
    # with a package step of its own has no node type for it.
    tail = {s.id: s for s in stages if s.id in ("engine-import", "engine-check", "package")}
    if "package" not in tail or "main" not in tail["package"].params:
        tail = {}
    nodes: list[dict] = []
    edges: list[dict] = []
    ports: dict[str, tuple[str, str]] = {}      # "<stage>:<artifact>" -> (node, port)
    missing: list[str] = []
    inputs: dict[str, dict] = {}

    titles = {"prompt": "Description", "path": "File", "licence": "Licence", "licence_note": "Licence note", "model_id": "Model id",
              "version": "Version", "script": "Blender script", "finishes": "Finishes (JSON)", "motions": "Motions"}

    def ask(stage: Stage, name: str, value: object, key: str | None = None) -> dict:
        """Declare an input that defaults to what was written, and refer to it."""
        spec = {"title": titles[name], "default": value}
        key = key or name
        if key == name and inputs.get(key, spec)["default"] != value:
            key = f"{stage.id}-{name}".replace(".", "-")
        inputs.setdefault(key, spec)
        return {"input": key}

    def connect(target: str, port: str, ref: str, stage_id: str) -> None:
        if ref not in ports:
            if ref.split(":", 1)[0] not in missing:    # already named if it is
                missing.append(f"{stage_id} (its {port} comes from {ref})")
            return
        source, out = ports[ref]
        edges.append({"id": f"{source}-{target}-{port}", "source": source, "sourcePort": out,
                      "target": target, "targetPort": port})

    for stage in stages:
        if stage.id in tail:
            continue
        name = _type_of(stage, stages)
        if name is None or (stage.id in _RESERVED and stage.id not in ("package", "engine-import", "engine-check")
                            and _OWN_IDS.get(stage.id) != name):
            missing.append(stage.id)
            continue
        kind = NODE_TYPES[name]
        node: dict = {"id": stage.id, "type": name}
        title = stage.title
        if kind.capability and stage.provider != kind.provider:
            node["provider"] = stage.provider
        values = {k: v for k, v in stage.params.items() if v is not None and k not in kind.fixed}
        extra = sorted(set(values) - set(kind.params))
        if extra:
            missing.append(f"{stage.id} (params {', '.join(extra)})")
        # A seed or a name nobody gave is each run's own, as in the built-in pipeline.
        if "seed" not in given and "seed" in values and params.get("seed") is not None:
            offset = values.pop("seed") - int(params["seed"])
            if offset:
                values["seed_offset"] = offset
        if "name" not in given:
            values.pop("name", None)
        if "seed" in kind.params and stage.params.get("seed") is None:
            values["seed"] = None
        if name == "image.generate":
            for frame in surfaces.FRAMES:
                before, after = frame.split("{}")
                prompt = str(values.get("prompt") or "")
                if prompt.startswith(before) and prompt.endswith(after):
                    subject = prompt[len(before):len(prompt) - len(after)]
                    values.update(prompt=subject, frame=frame)
                    title = title.replace(subject[:40], "{}")
                    break
        if title != kind.title:
            node["title"] = title
        # What another run would give another of: a model, a version of the asset, what to do to it.
        for k in ("model_id", "version", "script", "finishes", "motions"):
            if values.get(k):
                values[k] = ask(stage, k, values[k])
        if values.get("prompt"):
            values["prompt"] = ask(stage, "prompt", values["prompt"])
        if values.get("path") and name != "file.mask":    # a mask belongs to one picture
            values["path"] = ask(stage, "path", values["path"])
            key = values["path"]["input"]
            for k in _DECLARED:    # one licence for each file asked for
                if k in values:
                    values[k] = ask(stage, k, values[k], key.removesuffix("path") + k)
        if values:
            node["params"] = values
        if stage.approval:
            node["approval"] = stage.approval
        nodes.append(node)
        for port, ref in stage.inputs.items():
            connect(stage.id, port, ref, stage.id)
        for port, (_, artifact) in kind.outputs.items():
            ports[f"{stage.id}:{artifact}"] = (stage.id, port)
    if "package" in tail:
        node = {"id": "package", "type": ENGINE_EXPORT}
        if tail["package"].approval:
            node["approval"] = tail["package"].approval
        nodes.append(node)
        connect("package", "mesh", tail["package"].params["main"], "package")
        for port, ref in tail["package"].inputs.items():
            connect("package", port, ref, "package")
    if missing:
        raise PlanError(f"cannot write {pipeline.id} as a workflow yet: no node type for {', '.join(missing)}")
    for i, node in enumerate(nodes):
        node["position"] = {"x": 330 * i, "y": 0}
    data = {"schema": SCHEMA, "id": pipeline.id, "version": 1, "label": pipeline.title,
            **({"inputs": inputs} if inputs else {}), "nodes": nodes, "edges": edges}
    checked, wires, order = _check(data)
    main = pipeline.main_artifact
    if pipeline.follow_validate:    # as the run does: the model that was checked
        main = next((s.inputs["mesh"] for s in stages if s.id == "validate"), main)
    if main in ports and _main(data, checked, wires, order, {n: n for n in checked}) != main:
        data["main"] = ":".join(ports[main])
    compile_workflow(data)      # what is written must be readable
    return data
