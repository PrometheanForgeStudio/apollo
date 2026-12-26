"""One GLB from several that animate the same rig: `-- ORIGINAL.glb OUT.glb clip=sample.glb ...`.

The first sample is the model kept; each other gives only its motion. It is brought back to the
original's size: UniMate rescales what it animates (measured by blender-kiln: x2.14 on one child),
and poses it differently, so sizes are compared by surface area, not by the bounding box.
"""
import math
import sys

import bpy

original, out, *clips = sys.argv[sys.argv.index("--") + 1:]


def fresh():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps = 30          # before any import: clips keep their timing


def load(path):
    """The armature, the action it plays and the objects a file brought."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    arm = next((o for o in new if o.type == "ARMATURE"), None)
    if arm is None:
        sys.exit(f"merge_clips: {path} has no armature")
    data = arm.animation_data
    action = data and (data.action or next((s.action for t in data.nla_tracks for s in t.strips), None))
    return arm, action, new


def area(objects):
    total = 0.0
    bpy.context.view_layer.update()
    for o in objects:
        if o.type == "MESH" and o.find_armature():
            world = [o.matrix_world @ v.co for v in o.data.vertices]
            for poly in o.data.polygons:
                first = world[poly.vertices[0]]
                for a, b in zip(poly.vertices[1:], poly.vertices[2:]):
                    total += (world[a] - first).cross(world[b] - first).length / 2
    return total


fresh()
_, _, objects = load(original)
size = area(objects)

fresh()
first_name, first_path = clips[0].split("=", 1)
arm, action, objects = load(first_path)
if action is None:
    sys.exit(f"merge_clips: {first_path} holds no motion")
actions = [(first_name, action)]
for clip in clips[1:]:
    name, path = clip.split("=", 1)
    other, motion, new = load(path)
    if motion is None or [b.name for b in other.data.bones] != [b.name for b in arm.data.bones]:
        sys.exit(f"merge_clips: {path} does not animate the same rig")
    motion.use_fake_user = True
    actions.append((name, motion))
    for o in new:
        bpy.data.objects.remove(o)

data = arm.animation_data
data.action = None
for track in list(data.nla_tracks):
    data.nla_tracks.remove(track)
for name, action in actions:
    action.name = name
    track = data.nla_tracks.new()
    track.name = name
    strip = track.strips.new(name, int(action.frame_range[0]), action)
    if getattr(action, "slots", None) and hasattr(strip, "action_slot"):
        strip.action_slot = action.slots[0]

now = area(objects)
if size > 0 and now > 0:
    scale = math.sqrt(size / now)
    if abs(scale - 1) > 0.02:
        root = arm
        while root.parent:
            root = root.parent
        holder = bpy.data.objects.new("Scale", None)
        bpy.context.scene.collection.objects.link(holder)
        root.parent = holder
        holder.scale = (scale, scale, scale)
        print(f"merge_clips: scaled by {scale:.3f} to the original's size")

bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", export_animations=True,
                          export_animation_mode="NLA_TRACKS", export_force_sampling=True)
print(f"merge_clips: {out} with {[name for name, _ in actions]}")
