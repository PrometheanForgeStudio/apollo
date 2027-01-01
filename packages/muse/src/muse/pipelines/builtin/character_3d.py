"""The `character-3d` pipeline."""

from __future__ import annotations

import random

from muse import joints
from hephaestus import profile
from hephaestus.pipeline import ParamSpec, Pipeline, Stage
from muse.pipelines.builtin.from_picture import made_from_picture
from muse.pipelines.builtin.graft_stage import graft_stage
from muse.pipelines.builtin.motion import MOTION_PARAMS, animate_stage, chosen_motions
from muse.pipelines.builtin.skins import skin_stages, spot_fix_stages
from muse.pipelines.builtin.views import pixel_match
from muse.pipelines.params import cleanup, positive_number, required, texture_format, upright, is_yes
from muse.pipelines.steps.face_front import FACING, face_front
from muse.pipelines.steps.graft import GRAFT_INPUTS, graft_base, neck_cut
from muse.pipelines.steps.joints import joint_base, move_joints
from muse.pipelines.steps.rigged_version import rigged_version
from muse.pipelines.steps.unity_bone_names import unity_bone_names
from muse.pipelines.steps.validate_character import validate_character
from muse.pipelines.web import web_copy, web_stage
from muse.models.kiln_rig import provider as kiln_rig

LEARNED_RIGS = ("skintokens", "unirig")  # they predict the skeleton; the first is the default of the two
NEEDS_LEARNED = "(provider.rig=skintokens or unirig)"


def _joint_stages(p: dict) -> list[Stage]:
    """character-3d on an earlier version's rig: the joints move, then motions and checks as usual."""
    joints.parse(p.get("joints"))  # a bad list fails before anything runs
    version = str(p["joint_version"]).strip()
    stages = _character_3d_stages(
        {
            **p,
            "joint_version": None,
            "fix_version": None,
            "skin_version": None,
            "graft_version": None,
            "neck_cut": None,
            "hero_face": "no",
            "source": "import",
            "path": "-",
        }
    )
    after = stages[next(i for i, s in enumerate(stages) if s.id == "rig") + 1 :]
    return [
        Stage(
            "base",
            builtin=joint_base,
            title=f"Take the rig of {version}",
            params={"version": version},
            marks="processed",
        ),
        Stage(
            "rig",
            builtin=move_joints,
            title="Move the joints",
            params={"joints": p["joints"]},
            inputs={"mesh": "base:mesh", "report": "base:report"},
            marks="processed",
        ),
        *after,
    ]


def _character_3d_stages(p: dict) -> list[Stage]:
    """character-3d: import a mesh or make one from a picture, process it skin-safe, rig it,
    play preset motions on it, validate, engine-check, package."""
    if p.get("joint_version"):
        return _joint_stages(p)
    if p.get("fix_version"):
        return spot_fix_stages(
            p, _character_3d_stages({**p, "fix_version": None, "skin_version": None, "source": "import", "path": "-"})
        )
    if p.get("skin_version"):
        return skin_stages(p, _character_3d_stages({**p, "skin_version": None, "source": "import", "path": "-"}), True)
    height = positive_number(p, "target_height_m", None)
    budget = positive_number(p, "max_triangles", 20000, whole=True)
    texture = positive_number(p, "max_texture_px", 2048, whole=True)
    body = p.get("body") or "humanoid"
    if body not in ("humanoid", "quadruped"):
        raise ValueError(f"body must be humanoid or quadruped, not {body!r}")
    animal = body == "quadruped"
    facing = p.get("facing") or "front"
    if facing not in FACING:
        raise ValueError(f"facing must be one of {', '.join(FACING)}, not {facing!r}")
    rigger = p.get("provider.rig") or ("skintokens" if animal else "blender-rigify")
    motions = ",".join(m.strip() for m in str(p.get("motions") or "").split(",") if m.strip())
    ears = str(p.get("ears") or "").strip()
    if ears and len(ears.split(",")) != 6:
        raise ValueError("ears is six numbers in millimetres: left ear base X,Y,Z then tip X,Y,Z")
    from_version = str(p.get("from_version") or "").strip()
    bone_names = p.get("bone_names") or "keep"
    if bone_names not in ("keep", "unity"):
        raise ValueError(f"bone_names must be keep or unity, not {bone_names!r}")
    if (motions or bone_names == "unity") and rigger not in LEARNED_RIGS:
        raise ValueError(f"motions and Unity bone names need the SkinTokens or UniRig rig {NEEDS_LEARNED}")
    if animal:
        if rigger not in LEARNED_RIGS:
            raise ValueError(f"a four-legged animal needs the SkinTokens or UniRig rig {NEEDS_LEARNED}")
        if bone_names == "unity":
            raise ValueError("Unity Humanoid bone names are for humanoids")
    motions = chosen_motions(p, animal)
    regraft = str(p.get("graft_version") or "").strip()
    source = "regraft" if regraft else "version" if from_version else p.get("source") or "import"
    hero = "yes" if regraft else p.get("hero_face") or "no"
    if hero not in ("yes", "no"):
        raise ValueError(f"hero_face must be yes or no, not {hero!r}")
    if neck_cut(p) is not None and hero != "yes":
        raise ValueError("neck_cut is for a hero face (hero_face=yes, or graft_version)")
    if regraft and animal:
        raise ValueError("a hero face needs a humanoid")
    if hero == "yes" and not regraft:
        if source != "image" or animal:
            raise ValueError("a hero face needs a humanoid made from a picture (source=image)")
        if (p.get("provider.source") or "pixal3d") != "pixal3d":
            raise ValueError("a hero face needs Pixal3D (provider.source=pixal3d)")
    if regraft:
        stages = [
            Stage(
                "base",
                builtin=graft_base,
                title=f"Take the body and head of {regraft}",
                params={"version": regraft},
                marks="generated",
            ),
            graft_stage(p, {name: f"base:{name}" for name in GRAFT_INPUTS}),
        ]
        mesh = "graft:mesh"
    elif source == "version":
        stages = [
            Stage(
                "source",
                builtin=rigged_version,
                title=f"Take the model of {from_version}",
                params={"version": from_version},
                marks="generated",
            )
        ]
        mesh = "source:mesh"
    elif source == "image":
        seed = p.get("seed")
        if seed is None:
            seed = random.randrange(2**31)
            p["seed"] = seed
        stages, mesh = made_from_picture(p)
    else:
        stages = [
            Stage(
                "source",
                capability="source.import",
                provider="file-import",
                title="Import the mesh",
                params={
                    "path": required(p, "path", "a model file"),
                    "licence": p.get("licence") or "unknown",
                    "licence_note": p.get("licence_note") or "",
                },
                marks="generated",
            )
        ]
        mesh = "source:source"
    if hero == "yes" and not regraft:
        stages += _hero_stages(p, seed, mesh, budget, texture)
        mesh = "graft:mesh"
    if animal or FACING[facing]:
        stages.append(
            Stage(
                "face-front",
                builtin=face_front,
                title="Turn it to face forward",
                params={"degrees": FACING[facing], "square": animal},
                inputs={"mesh": mesh},
                marks="generated",
            )
        )
        mesh = "face-front:mesh"
    stages += [
        Stage(
            "inspect-raw",
            capability="mesh.inspect",
            provider="gltf-inspect",
            title="Measure the raw mesh",
            inputs={"mesh": mesh},
            timeout_s=300,
        ),
        Stage(
            "process",
            capability="mesh.process",
            provider="blender-process",
            title="Clean up for a game engine",
            inputs={"mesh": mesh},
            marks="processed",
            timeout_s=1800,
            params={
                "cleanup": cleanup(p),
                "max_triangles": budget,
                "target_height_m": height,
                "join": hero == "yes",
                "make_uvs": True,
                "upright": upright(p, False),
                "max_texture_px": texture,
                "texture_format": texture_format(p),
            },
        ),
        Stage(
            "rig",
            capability="mesh.rig",
            provider=rigger,
            title="Rig the character",
            inputs={"mesh": "process:mesh"},
            marks="processed",
            timeout_s=1800,
            params={
                "target_height_m": height,
                "skin": True,
                **({"body": body} if animal else {}),
                **{k: p[k] for k in ("allow_missing", "lids", "ears") if p.get(k) and rigger in LEARNED_RIGS},
            },
        ),
    ]
    rigged = "rig:mesh"
    if motions:
        stages.append(animate_stage(p, rigged, motions, animal))
        rigged = "animate:mesh"
    if bone_names == "unity":
        stages.append(
            Stage(
                "bone-names",
                builtin=unity_bone_names,
                title="Unity Humanoid bone names",
                inputs={"mesh": rigged},
                marks="processed",
            )
        )
        rigged = "bone-names:mesh"
    if is_yes(p, "web_copy", "no"):
        stages.append(web_stage({"mesh": rigged}))
    stages += [
        Stage(
            "validate",
            builtin=validate_character,
            title="Validate (character-3d profile)",
            marks="validated",
            inputs={"mesh": rigged, "processing": "rig:report"},
            params={"max_triangles": budget, "target_height_m": height, "max_texture_px": texture},
            approval="after",
        ),
        Stage(
            "preview",
            capability="render.preview.png",
            provider="blender-thumbnail",
            title="Preview thumbnail",
            inputs={"mesh": rigged},
            params={"size": 512},
            timeout_s=600,
            optional=True,
        ),
    ]
    stages += profile.current().delivery(
        p,
        rigged,
        slow_check=True,
        engine_marks="engine-verified",
        approval_before_package=True,
        extras=web_copy(stages),
    )
    return stages


HEAD_SHARE = 1 / 3  # of the triangle budget; the head's own texture is what sharpens the face


def _hero_stages(p: dict, seed: int, body: str, budget: int, texture: int) -> list[Stage]:
    """The head again, built on its own from an upscaled crop so the face gets all of the engine's
    detail, then grafted onto the body. A throwaway rig of the body says where the head is."""
    head_budget = int(budget * HEAD_SHARE)

    def reduce(stage_id: str, mesh: str, triangles: int, title: str) -> Stage:
        return Stage(
            stage_id,
            capability="mesh.process",
            provider="blender-process",
            title=title,
            inputs={"mesh": mesh},
            marks="generated",
            timeout_s=1800,
            params={
                "max_triangles": triangles,
                "target_height_m": None,
                "join": True,
                "make_uvs": True,
                "upright": False,
                "max_texture_px": texture,
                "texture_format": "keep",
            },
        )

    stages = [
        reduce("body-process", body, budget - head_budget, "Reduce the body"),
        Stage(
            "body-rig",
            capability="mesh.rig",
            provider="unirig" if p.get("provider.rig") == "unirig" else "skintokens",
            title="Find the head",
            inputs={"mesh": "body-process:mesh"},
            marks="generated",
            timeout_s=1800,
            params={"target_height_m": None, "skin": True},
        ),
        Stage(
            "head-crop",
            capability="image.head-crop",
            provider="head-crop",
            title="Crop and upscale the head",
            inputs={"body": "body-process:mesh", "rig": "body-rig:mesh", "cutout": "cutout:image"},
            marks="generated",
            timeout_s=900,
        ),
        Stage(
            "head-cutout",
            capability="image.remove-background",
            provider="birefnet",
            title="Cut out the head",
            inputs={"image": "head-crop:image"},
            marks="generated",
        ),
        Stage(
            "head-source",
            capability="mesh.generate.from-image",
            provider="pixal3d",
            title="Make the head",
            params={"seed": seed},
            inputs={"image": "head-cutout:image"},
            marks="generated",
        ),
    ]
    head = "head-source:mesh"
    for paint in pixel_match(p, "pixal3d"):
        paint.id, paint.title = "head-pixel-match", "Paint the head from the picture"
        paint.inputs = {k: v.replace("source:", "head-source:") for k, v in paint.inputs.items()}
        stages.append(paint)
        head = "head-pixel-match:mesh"
    return stages + [
        reduce("head-process", head, head_budget, "Reduce the head"),
        graft_stage(p, dict(GRAFT_INPUTS)),
    ]


CHARACTER_3D = Pipeline(
    id="character-3d",
    title="3D character",
    category="character",
    description="A rigged character for a game engine: import a mesh, clean it up in Blender (skin-safe), "
    "rig it with Blender Rigify, validate it, check it imports in Godot, and package it.",
    params=[
        ParamSpec(
            "path",
            "GLB file",
            "file",
            None,
            help="A character mesh (GLB/GLTF), one character",
            show_when={"source": ["import"]},
        ),
        ParamSpec(
            "licence",
            "File's licence",
            "choice",
            "unknown",
            ["unknown", "not-applicable", "commercial-clear", "conditional", "non-commercial"],
            help="what you know about the file's rights; recorded as your declaration, not as verified",
        ),
        ParamSpec("licence_note", "Licence note", "text", None),
        ParamSpec("seed", "Seed", "number", 1),
        ParamSpec("target_height_m", "Height (m)", "number", 1.8, help="scaled to this; leave empty to keep"),
        ParamSpec(
            "max_triangles",
            "Triangle budget",
            "number",
            None,
            help="empty: the most for the asset's detail tier, else 20,000",
        ),
        ParamSpec(
            "cleanup",
            "Reduce by",
            "choice",
            "auto",
            ["auto", "rebuild", "quads", "decimate"],
            help="auto: rebuild only a heavy, broken mesh · rebuild: a new sealed surface with baked "
            "textures · quads: the same with quad topology · decimate: collapse edges only",
        ),
        ParamSpec("max_texture_px", "Max texture size (px)", "number", 2048),
        ParamSpec(
            "source",
            "Where the mesh comes from",
            "choice",
            "import",
            ["import", "image"],
            "image: a picture of the character standing in an A or T pose",
        ),
        ParamSpec("image", "Picture of the character", "file", None, show_when={"source": ["image"]}),
        ParamSpec(
            "picture_model",
            "Picture model",
            "choice",
            "flux",
            ["flux", "qwen"],
            help="draws the pictures: FLUX.2 Klein, or Qwen-Image (approve its licence warning first)",
        ),
        ParamSpec(
            "back_view",
            "Back of the subject",
            "choice",
            "none",
            ["none", "draw"],
            help="draw: the back is drawn from the front picture and both shape the model",
            show_when={"source": ["image"]},
        ),
        ParamSpec(
            "back_image",
            "Picture from behind",
            "file",
            None,
            help="your own back view: same pose, size and framing; used instead of drawing one",
            show_when={"source": ["image"]},
        ),
        ParamSpec(
            "side_view",
            "Sides of the subject",
            "choice",
            "none",
            ["none", "draw"],
            help="draw: the right side is drawn and mirrored for the left; needs a back view",
            show_when={"source": ["image"]},
        ),
        ParamSpec(
            "right_image",
            "Picture of its right side",
            "file",
            None,
            help="seen from its right, its front pointing to the picture's right edge",
            show_when={"source": ["image"]},
        ),
        ParamSpec(
            "left_image",
            "Picture of its left side",
            "file",
            None,
            help="optional; without it the right side is mirrored",
            show_when={"source": ["image"]},
        ),
        ParamSpec(
            "approve_cutout",
            "Check the cut-out first",
            "choice",
            "no",
            ["no", "yes"],
            help="yes: wait for your approval of the background removal before the mesh is made (needs BiRefNet)",
            show_when={"source": ["image"]},
        ),
        ParamSpec(
            "pixel_match",
            "Paint from the picture",
            "choice",
            "yes",
            ["yes", "no"],
            help="copy the picture's own pixels onto the parts it can see",
            show_when={"source": ["image"]},
        ),
        ParamSpec(
            "image_licence",
            "Picture's licence",
            "choice",
            "unknown",
            ["unknown", "not-applicable", "commercial-clear", "conditional", "non-commercial"],
            show_when={"source": ["image"]},
        ),
        ParamSpec(
            "upright",
            "Stand it upright",
            "choice",
            "auto",
            ["auto", "yes", "no"],
            help="auto: off. The straightening is made for props and tips a character with its arms out",
        ),
        ParamSpec(
            "provider.rig",
            "Rig",
            "choice",
            "blender-rigify",
            ["blender-rigify", *LEARNED_RIGS],
            help="skintokens or unirig: learned skeleton and weights, needed for motions and for animals; "
            "unirig needs Linux with an NVIDIA card and is unproven",
        ),
        ParamSpec(
            "hero_face",
            "Hero face",
            "choice",
            "no",
            ["no", "yes"],
            help="build the head again on its own from an upscaled crop, for a sharper face; "
            "a second 3D build, so it takes much longer",
            show_when={"source": ["image"]},
        ),
        ParamSpec(
            "neck_cut",
            "Neck cut (% of height)",
            "number",
            None,
            help="hero face: where the new head ends and the body's collar begins, when the neckline "
            "comes out ragged; a little above the bottom of the head's range in the graft report. "
            "Empty swaps the whole head region",
        ),
        ParamSpec(
            "graft_version",
            "Graft again from version",
            "text",
            None,
            help="e.g. v0001: reuse that hero version's body and head and only redo the graft, rig and "
            "motions, to try another neck cut in minutes",
        ),
        ParamSpec(
            "body",
            "Body",
            "choice",
            "humanoid",
            ["humanoid", "quadruped"],
            help="quadruped: a standing four-legged animal (rig: skintokens or unirig); set the height to its own",
        ),
        ParamSpec(
            "facing",
            "Where the head points",
            "choice",
            "front",
            ["front", "left", "right", "back"],
            help="in the picture or file, seen from the front; it is turned to face forward",
        ),
        ParamSpec(
            "motions",
            "Motions",
            "text",
            None,
            help="comma separated: " + ", ".join(sorted(kiln_rig.catalogue())) + "; a quadruped has idle and walk",
            show_when={"provider.rig": [*LEARNED_RIGS]},
        ),
        *MOTION_PARAMS,
        ParamSpec(
            "from_version",
            "Rig the model of version",
            "text",
            None,
            help="e.g. v0001: take that version's model (an imported one, say) instead of a file",
        ),
        ParamSpec(
            "allow_missing",
            "Bones the rig may lack",
            "text",
            None,
            help="comma separated, e.g. RightHand for a hand fused to the body",
            show_when={"provider.rig": [*LEARNED_RIGS]},
        ),
        ParamSpec(
            "lids",
            "Eyelid objects",
            "text",
            None,
            help="comma separated names of separate eyelid shells: they get bones",
            show_when={"provider.rig": [*LEARNED_RIGS]},
        ),
        ParamSpec(
            "ears",
            "Ear bones",
            "text",
            None,
            help="left ear base and tip in mm, X,Y,Z,X,Y,Z; the right ear is mirrored",
            show_when={"provider.rig": [*LEARNED_RIGS]},
        ),
        ParamSpec(
            "joint_version",
            "Move joints of version",
            "text",
            None,
            help="e.g. v0001: that version's rig with some joints moved, then its motions again",
        ),
        ParamSpec(
            "joints",
            "Joints to move",
            "textarea",
            None,
            help="name=dx,dy,dz; … in metres: x to the model's left, y up, z forward",
        ),
        ParamSpec(
            "bone_names",
            "Bone names",
            "choice",
            "keep",
            ["keep", "unity"],
            help="unity: names Unity's Humanoid avatar maps by itself",
            show_when={"provider.rig": [*LEARNED_RIGS]},
        ),
        ParamSpec(
            "web_copy",
            "Compressed web copy",
            "choice",
            "no",
            ["no", "yes"],
            help="also write .web.glb files with gltfpack (meshopt; needs a loader that reads it)",
        ),
        ParamSpec("texture_format", "Texture format", "choice", "keep", ["keep", "webp"]),
        ParamSpec(
            "skin_version",
            "New skin for version",
            "text",
            None,
            help="e.g. v0001: new paint on that version's shape, so its rig and motions still fit",
        ),
        ParamSpec("skin", "What to change", "text", None, help="e.g. make the skirt gold"),
        ParamSpec("skin_seed", "Skin seed", "number", None, help="another number draws the new picture again"),
        ParamSpec(
            "fix_version",
            "Fix spots on version",
            "text",
            None,
            help="e.g. v0001: reuse that version's mesh and repair the marked spots",
        ),
        ParamSpec("spots", "Spots", "textarea", None, help="mode,x,y,z,size; … with mode fill, smooth or repaint"),
        ParamSpec(
            "brushes",
            "Picture brush",
            "textarea",
            None,
            help='[{"on": "front" or "back", "mask": a PNG, white where painted, "text": what goes there}]',
            show_when={"source": ["image"]},
        ),
    ],
    build=_character_3d_stages,
    main_artifact="rig:mesh",
    follow_validate=True,
)
