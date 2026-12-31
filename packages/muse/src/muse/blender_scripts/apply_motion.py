"""Play another skeleton's motion on a rigged model. Run by Blender.

Args (JSON): input (the rigged GLB), motion (GLB, FBX or BVH), clip (its name in the file, else the
first), output, name, report.

Bones are matched by name, without the prefixes rigs add. Each matched bone turns as its partner
turns away from its own rest pose. Arms and legs that rest at another angle (an A-pose against a
T-pose) are first turned to the motion's rest; the proportions may differ. The hips also move,
scaled by the height they stand at.
"""

import os
import re
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(__file__))

import bpy  # noqa: E402
from mathutils import Matrix  # noqa: E402

import common  # noqa: E402

# Other names for the same bone, to the one they are matched by.
SAME = {"pelvis": "hips", "hip": "hips", "spine1": "spine01", "spine2": "spine02", "chest": "spine02",
        "leftupperarm": "leftarm", "rightupperarm": "rightarm", "leftlowerarm": "leftforearm",
        "rightlowerarm": "rightforearm", "leftupperleg": "leftupleg", "rightupperleg": "rightupleg",
        "leftthigh": "leftupleg", "rightthigh": "rightupleg", "leftlowerleg": "leftleg",
        "rightlowerleg": "rightleg", "leftshin": "leftleg", "rightshin": "rightleg", "leftclavicle": "leftshoulder",
        "rightclavicle": "rightshoulder"}


# The limb bones whose rest angle is taken into account, to the bone that shows which way each points.
LIMBS = {f"{side}{bone}": f"{side}{child}" for side in ("left", "right")
         for bone, child in (("arm", "forearm"), ("forearm", "hand"), ("upleg", "leg"), ("leg", "foot"))}


def key(name: str) -> str:
    """"mixamorig:LeftArm", "upper_arm.L" and "Left_Arm" meet in one spelling."""
    bare = name.split(":")[-1].lower()
    side = ""
    if found := re.search(r"[._ -]([lr])$", bare):
        side, bare = {"l": "left", "r": "right"}[found.group(1)], bare[:found.start()]
    bare = side + re.sub(r"[^a-z0-9]", "", bare)
    return SAME.get(bare, bare)


def armature(objects, what):
    found = next((o for o in objects if o.type == "ARMATURE"), None)
    if found is None:
        sys.exit(f"apply_motion: {what} has no skeleton")
    return found


def take(path):
    before = set(bpy.data.objects)
    kind = Path(path).suffix.lower()
    if kind == ".bvh":
        bpy.ops.import_anim.bvh(filepath=path, update_scene_fps=False, update_scene_duration=True,
                                rotate_mode="QUATERNION")
    elif kind == ".fbx":
        bpy.ops.import_scene.fbx(filepath=path)
    else:
        bpy.ops.import_scene.gltf(filepath=path)
    return [o for o in bpy.data.objects if o not in before]


def action_of(rig, wanted):
    """The clip of that name, or the file's first one."""
    data = rig.animation_data
    clips = {t.name: s.action for t in data.nla_tracks for s in t.strips} if data else {}
    if data and data.action:
        clips.setdefault(data.action.name, data.action)
    if wanted and wanted not in clips:
        sys.exit(f"apply_motion: there is no clip {wanted!r}; the file holds {', '.join(clips) or 'none'}")
    action = clips.get(wanted) or next(iter(clips.values()), None)
    if action is None:
        sys.exit("apply_motion: the motion file holds no motion")
    for track in data.nla_tracks:
        track.mute = True
    data.action = action
    if getattr(action, "slots", None):
        data.action_slot = action.slots[0]
    return action


a = common.args()
common.empty_scene()
scene = bpy.context.scene
scene.render.fps = 30  # before any import: clips keep their timing
target = armature(take(a["input"]), "the model")
if target.animation_data:  # it is posed by the new motion alone
    for track in list(target.animation_data.nla_tracks):
        target.animation_data.nla_tracks.remove(track)
    target.animation_data.action = None
common.drop_bone_shapes()
new = take(a["motion"])
source = armature(new, "the motion file")
moving = action_of(source, a.get("clip"))
start, end = (int(v) for v in moving.frame_range)

theirs = {key(b.name): b.name for b in source.data.bones}
pairs = [(bone.name, theirs[key(bone.name)]) for bone in target.data.bones if key(bone.name) in theirs]
if len(pairs) < 8:
    sys.exit(f"apply_motion: only {len(pairs)} bones have the same name in both skeletons "
             f"(the model has {', '.join(b.name for b in list(target.data.bones)[:8])}, …)")


def rest(rig, name):
    return (rig.matrix_world @ rig.data.bones[name].matrix_local).to_quaternion()


def head(rig, name):
    return rig.matrix_world @ rig.data.bones[name].head_local


hips = next(((t, s) for t, s in pairs if key(t) == "hips"), None)
scale = 1.0
if hips:
    floor_t = min((target.matrix_world @ b.head_local).z for b in target.data.bones)
    floor_s = min((source.matrix_world @ b.head_local).z for b in source.data.bones)
    height_s = head(source, hips[1]).z - floor_s
    scale = (head(target, hips[0]).z - floor_t) / height_s if height_s > 1e-6 else 1.0

def swings() -> dict:
    """For each limb bone, the turn from the model's rest direction to the motion's."""
    named = {key(t): (t, s) for t, s in pairs}
    turns = {}
    for bone, child in LIMBS.items():
        if bone in named and child in named:
            ours = head(target, named[child][0]) - head(target, named[bone][0])
            theirs_way = head(source, named[child][1]) - head(source, named[bone][1])
            if ours.length > 1e-6 and theirs_way.length > 1e-6:
                turns[named[bone][0]] = ours.rotation_difference(theirs_way)
    for side in ("left", "right"):  # a hand goes on as its forearm does
        if f"{side}hand" in named and f"{side}forearm" in named and named[f"{side}forearm"][0] in turns:
            turns[named[f"{side}hand"][0]] = turns[named[f"{side}forearm"][0]]
    return turns


swing = swings()
action = bpy.data.actions.new(a["name"])
action.use_fake_user = True
target.animation_data_create().action = action
for bone in target.pose.bones:
    bone.rotation_mode = "QUATERNION"
matched = dict(pairs)
order = sorted(target.pose.bones, key=lambda b: len(b.parent_recursive))
for frame in range(start, end + 1):
    scene.frame_set(frame)
    world = {}
    for bone in order:
        name = bone.name
        parent = bone.parent.name if bone.parent else None
        # How the bone stands when only its parents have turned.
        carried = world[parent] @ rest(target, parent).inverted() @ rest(target, name) if parent else rest(target, name)
        if name in matched:
            posed = (source.matrix_world @ source.pose.bones[matched[name]].matrix).to_quaternion()
            turned = posed @ rest(source, matched[name]).inverted()
            wanted = turned @ swing[name] @ rest(target, name) if name in swing else turned @ rest(target, name)
        else:
            wanted = carried
        world[name] = wanted
        bone.rotation_quaternion = carried.inverted() @ wanted
        bone.keyframe_insert("rotation_quaternion", frame=frame - start + 1)
    if hips:
        moved = (source.matrix_world @ source.pose.bones[hips[1]].matrix).translation - head(source, hips[1])
        bone = target.pose.bones[hips[0]]
        local = (target.matrix_world @ target.data.bones[hips[0]].matrix_local).to_3x3().inverted()
        bone.location = local @ (moved * scale)
        bone.keyframe_insert("location", frame=frame - start + 1)

for o in new:
    bpy.data.objects.remove(o, do_unlink=True)
for other in [x for x in bpy.data.actions if x != action]:
    bpy.data.actions.remove(other)
data = target.animation_data
data.action = None
track = data.nla_tracks.new()
track.name = a["name"]
strip = track.strips.new(a["name"], 1, action)
if getattr(action, "slots", None) and hasattr(strip, "action_slot"):
    strip.action_slot = action.slots[0]
for bone in target.pose.bones:
    bone.matrix_basis = Matrix.Identity(4)
scene.frame_start, scene.frame_end = 1, end - start + 1
bpy.ops.export_scene.gltf(filepath=a["output"], export_format="GLB", export_yup=True,
                          export_animation_mode="NLA_TRACKS")
common.write_report(a["report"], {"blender": bpy.app.version_string, "bones_matched": len(pairs),
                                  "bones": len(target.data.bones), "frames": end - start + 1, "clip": a["name"]})
