# Rigging

Adapted from blender-kiln (MIT, see NOTICE).

## Which rig

Rig after cleanup, once the mesh is final and **welded**. Measure first:

```python
for o in common.mesh_objects():
    n = len(o.data.vertices)
    print(o.name, "vertices", n, "-> deform bones it can carry:", n // 20)
```

(`inspect_model` gives the same counts; its `vertices` are split at UV seams and hard edges, so
`open_after_weld` and a weld first give the honest number.)

Route by character first. Measured on one bent pose per character, as the area of skin passing
through skin once posed (mm², lower is better):

| Character | Rigify or hand rig | SkinTokens |
|---|---:|---:|
| Chibi child built by script (15,344 vertices) | 3,926 (Rigify basic human) | **2,985** |
| Generated humanoid, a hand fused to the hip | 50,680 (Rigify basic human) | **20,917** (the fused arm 15,491 → 1,507) |
| Cat built by script, bent | 2,698 (own skeleton, automatic weights) | **2,393** |
| Same cat, walk, mean of 32 frames | **359** | 527 (worst frame 970 against 615) |
| Same cat's raw voxel skin, decimated like a generated mesh | **3,244** | 4,793 (walk 846 against 581) |

So: a humanoid, or any mesh you did not build → SkinTokens. A quadruped you built → a hand-built
skeleton. A generated quadruped → both, keep the better.

Without SkinTokens (say so with these numbers, and point to Models & tools), pick a hand or Rigify
rig by size:

| Mesh vertices | Choose | Deform bones | Vertices per bone |
|---:|---|---:|---:|
| under 700 | hand-built, 12-20 bones | 12-20 | 20-35 |
| 700 to 3,000 | Rigify basic human | 35 | 20-85 |
| over 3,000 | Rigify human | 160 | 20+ |
| quadruped | hand-built, Mixamo names | 20-30 | 20+ |

**A full Rigify human needs about 3,200 vertices to be worth it.** Measured on the same 370-vertex
figure, same pose:

| | Rigify human | Rig sized to the mesh |
|---|---:|---:|
| Deform bones | 160 | 13 |
| Vertices per deform bone | **2.3** | **28.5** |
| Deform bones influencing nothing | **107 of 160** | 0 |
| Max influences per vertex | 9 | 6 |
| Result | head detaches at the neck, limbs collapse into the torso | volume held, pose readable |

## `character-3d`

It imports or takes the model, turns it to face forward, **cleans it (reducing to
`max_triangles`, 20000 unless said, so pass the model's own count or more to keep its mesh)**, rigs
it, plays any motions, validates (the person accepts) and packages.

| Parameter | Value |
|---|---|
| `from_version` | rig the finished model of this version (an imported or script-built one) |
| `source` `import` + `path`, or `image` + `image` | a file in the project, or a picture (needs the image-to-3D tools) |
| `provider.rig` | `blender-rigify` (default) or `skintokens` (needed for motions, Unity names, quadrupeds) |
| `body` | `humanoid` (default) or `quadruped` |
| `facing` | where the head points now: `front` (default), `left`, `right`, `back` |
| `target_height_m` | scale to this height; leave out to keep |
| `max_triangles`, `cleanup` (`auto`, `rebuild`, `quads`, `decimate`), `max_texture_px` | cleanup limits |
| `allow_missing` | SkinTokens: comma-separated bones the rig may lack, e.g. `RightHand` |
| `lids` | SkinTokens: names of separate eyelid shell objects; they get `LeftEyelid` / `RightEyelid` |
| `ears` | SkinTokens: six numbers in mm, the left ear's base x,y,z and tip x,y,z (Blender axes); the right is mirrored; adds `LeftEar` / `RightEar` |
| `motions` and their options | as in `references/animation.md` |
| `bone_names` | `keep` or `unity` (renames to Unity Humanoid names; humanoids, SkinTokens). Do it last: preset motions need the original names |
| `joint_version` + `joints` | move joints of an earlier rig (§ Fixing joints) |
| `web_copy`, `engine` | a compressed copy; godot, unreal, unity, generic |

## The learned auto-rig (SkinTokens)

SkinTokens (VAST-AI, MIT code and checkpoints) predicts a skeleton and skin weights from the mesh
alone. About 5.6 GB on disk, 35-54 s and about 7 GB of memory per mesh on an Apple M-series. Its
training data (ArticulationXL 2.0, VRoid Hub, ModelsResource) has no stated licence, and
ModelsResource hosts models taken from games: say so for a commercial asset.

What Apollo's run does to its raw output:
- **Names.** Raw bones are `bone_0…`, and the tree differs from mesh to mesh (connector bones,
  a clavicle or not, three finger bones or one). Limbs are found as the subtrees off the centre
  line, paired left and right; the legs are the pair attached nearest the root.
- **Fails loudly** when a needed bone is missing: a hand fused to the hip comes back as
  `RightHand: the right arm chain is ['RightShoulder', 'RightArm', 'RightForeArm']`. Separate the
  limb in the mesh (change-asset), or pass `allow_missing` if the person accepts a rig that the
  quadruped tool would refuse.
- **A model facing +Y is refused**, not mirrored: set `facing`.
- **Cleans** to at most 4 influences, normalised; drops small islands of a bone's weight far from
  its region; gives an unweighted vertex its neighbour's. Weights under 0.01 are kept (dropping them
  put 99 mm² more skin through skin on a child's leg).
- **Adds the face**: SkinTokens has no ears or eyelids; `lids` and `ears` add them, each lid shell
  100 % to its bone and the skin on none of them.
- **A separate part** (no weights of its own) goes 100 % to the bone nearest its centre.

Limits: **it is not repeatable** (it samples, seeding does not fix it on Apple GPUs: joints up to
8 mm apart between two runs, one child 2,193 mm² on one run and 2,985 on another), so pose-check
every rig it makes. Lids and ears were checked on test shapes, not real characters.

## Hand-built skeleton

A rig that only holds a pose can be coarse. One that will be **animated** needs a joint wherever the
body really bends: a leg of one bone cannot fold a knee, whatever drives it. Names (Mixamo style;
motion tools read them):

| Part | Chain |
|---|---|
| Spine | `Hips` → `Spine` → `Spine1` → `Neck` → `Head` → `HeadTop_End` |
| Hind leg / leg | `LeftUpLeg` → `LeftLeg` → `LeftFoot` → `LeftToeBase` (and `Right…`) |
| Fore leg / arm | `LeftArm` → `LeftForeArm` → `LeftHand` → `LeftFingers` (parented to `Spine1`) |
| Tail | `Tail1` → `Tail2` → … (from `Hips`) |
| Ears | `LeftEar`, `RightEar` (from `Head`) |
| Eyelids, flat eyes | `LeftEyelid`, `RightEyelid` or `LeftEye`, `RightEye` (from `Head`) |

Required by the quadruped motions: `Hips`, `Spine1`, `Neck`, `Head` and every `Left…`/`Right…` leg
and arm bone. Required by the humanoid presets: `Hips`, `Head`, both `UpLeg`, `Leg`, `Foot`, `Arm`,
`ForeArm`. Do **not** use Rigify's quadruped metarig: its names (`spine`, `front_thigh.L`…) are not
read by these tools.

To place joints on a mesh you did not model, take the centroid of the limb's vertices in thin
horizontal slices at the heights of the bends (on a 0.4 m cat: 22 cm for knee and elbow, 9-10 cm
for hock and wrist, 3 cm for the paw):

```python
def slice_centre(obj, z, half=0.008, side=0, front=None):
    """Mean of the vertices within `half` of height z; side +1 keeps x > 0, -1 x < 0;
    front True keeps y < 0 (the model faces -Y)."""
    pts = [obj.matrix_world @ v.co for v in obj.data.vertices]
    pts = [p for p in pts if abs(p.z - z) < half and (side == 0 or p.x * side > 0)
           and (front is None or (p.y < 0) == front)]
    return sum(pts, mathutils.Vector()) / len(pts) if pts else None
```

Build the armature and weight it, in one `change_model` script (the mesh already welded and its
transforms applied). This example is a quadruped's skeleton on a box-shaped body; **replace the
coordinates** with your slices:

```python
J = {  # world metres; the model faces -Y, its left is +X
    "Hips": ((0, .16, .24), (0, .04, .25)), "Spine": ((0, .04, .25), (0, -.06, .25)),
    "Spine1": ((0, -.06, .25), (0, -.14, .26)), "Neck": ((0, -.14, .26), (0, -.19, .31)),
    "Head": ((0, -.19, .31), (0, -.25, .34)),
}
parents = {"Spine": "Hips", "Spine1": "Spine", "Neck": "Spine1", "Head": "Neck"}
for side, x in (("Left", .07), ("Right", -.07)):
    for chain, root, pts in (
        (("UpLeg", "Leg", "Foot", "ToeBase"), "Hips",
         ((x, .15, .22), (x, .13, .13), (x, .17, .07), (x, .15, .02), (x, .11, .01))),
        (("Arm", "ForeArm", "Hand", "Fingers"), "Spine1",
         ((x, -.12, .22), (x, -.10, .13), (x, -.12, .06), (x, -.13, .02), (x, -.17, .01)))):
        prev = root
        for i, part in enumerate(chain):
            J[side + part] = (pts[i], pts[i + 1])
            parents[side + part] = prev
            prev = side + part

arm = bpy.data.armatures.new("SK_Armature")
rig = bpy.data.objects.new("SK_Armature", arm)
bpy.context.collection.objects.link(rig)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode="EDIT")
for name, (head, tail) in J.items():
    bone = arm.edit_bones.new(name)
    bone.head, bone.tail = head, tail
for name, parent in parents.items():
    arm.edit_bones[name].parent = arm.edit_bones[parent]
bpy.ops.object.mode_set(mode="OBJECT")

skin = max(common.mesh_objects(), key=lambda o: len(o.data.vertices))
common.select_only([skin, rig], active=rig)
bpy.ops.object.parent_set(type="ARMATURE_AUTO")
deform = sum(1 for b in arm.bones if b.use_deform)
empty = [g.name for g in skin.vertex_groups
         if not any(x.group == g.index and x.weight > 0.01 for v in skin.data.vertices for x in v.groups)]
loose = sum(1 for v in skin.data.vertices if not any(x.weight > 0.001 for x in v.groups))
print("deform bones", deform, "vertices per bone", round(len(skin.data.vertices) / deform, 1))
print("bones that move nothing", empty, "unweighted vertices", loose)
```

"Bone heat weighting: failed" or every vertex unweighted means the mesh is not clean: weld it, remove
inner faces, apply scale. Eyes, a helmet or a prop hanging from a bone by parenting are fine for
Blender, but tools that read skin weights drop them: Apollo's `animate-3d` folds them into the skin
first (100 % to their bone, in the rest pose).

**Rig the welded mesh, never the split one.** Measured on one cat, 26 bones, same pose:

| | Vertices | Corners bent over 5° (shading) | Widest tear |
|---|---:|---:|---:|
| Weighted as shipped (split edges) | 1,856 | 26.7 % | **12.5 cm**, 2,798 vertex pairs pulled apart |
| Plain merge, then weighted | 466 | **94.5 %** (re-smoothed) | 0 |
| Weld keeping normals, then weighted | 466 | 26.7 % (unchanged) | **0** |

The weld that keeps the shading is `weld_keep_shading` in the create-asset skill,
`references/topology.md`: copy it into your script before the rig. The export splits the vertices
again where the normals differ and gives each copy the same weights, so the tear does not come back.

## Check the rig, do not assume

Any deform bone that moves nothing means the rig is too dense: go down a tier
(`inspect_model` → `bones_that_move_nothing`). Then run the validator
(`references/characters.md` § Validator), then **bend it** about 40° at every leg joint, the spine
and the tail, and measure: a picture hides a tear the width of a face. In a script that only checks
(its changes are saved as a version, so remove the pose at the end):

```python
import math
import numpy as np
from collections import defaultdict
from mathutils.bvhtree import BVHTree

rig = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
skin = max(common.mesh_objects(), key=lambda o: len(o.data.vertices))
POSE = {"LeftUpLeg": 30, "RightUpLeg": -30, "LeftLeg": 75, "RightLeg": 40,
        "LeftArm": 30, "RightArm": -30, "LeftForeArm": 75, "Spine1": 20, "Neck": 30, "Tail1": 50}

def evaluated():
    bpy.context.view_layer.update()
    ev = skin.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = ev.to_mesh()
    mesh.calc_loop_triangles()
    co = np.array([ev.matrix_world @ v.co for v in mesh.vertices])
    tris = [tuple(t.vertices) for t in mesh.loop_triangles]
    ev.to_mesh_clear()
    return co, tris

def crossing_mm2(co, tris):
    keys = [tuple(k) for k in np.round(rest, 5)]
    bvh = BVHTree.FromPolygons(co.tolist(), tris, all_triangles=True)
    hit = set()
    for i, j in bvh.overlap(bvh):
        if i != j and not {keys[v] for v in tris[i]} & {keys[v] for v in tris[j]}:
            hit |= {i, j}
    area = lambda t: np.linalg.norm(np.cross(rest[t[1]] - rest[t[0]], rest[t[2]] - rest[t[0]])) / 2
    return hit, sum(area(tris[i]) for i in hit) * 1e6

saved = rig.animation_data.action if rig.animation_data else None
if saved:
    rig.animation_data.action = None
for pb in rig.pose.bones:
    pb.matrix_basis.identity()
rest, tris = evaluated()
rest_hits, _ = crossing_mm2(rest, tris)
for name, deg in POSE.items():
    pb = rig.pose.bones.get(name)
    if pb:
        pb.rotation_mode = "XYZ"
        pb.rotation_euler.x = math.radians(deg)
posed, _ = evaluated()
hits, _ = crossing_mm2(posed, tris)
area = lambda t: np.linalg.norm(np.cross(rest[t[1]] - rest[t[0]], rest[t[2]] - rest[t[0]])) / 2
print("skin through skin when bent, mm2:", round(sum(area(tris[i]) for i in hits - rest_hits) * 1e6))
same = defaultdict(list)
for i, p in enumerate(np.round(rest, 5)):
    same[tuple(p)].append(i)
tear = max((np.linalg.norm(posed[a] - posed[b]) for g in same.values() for a in g for b in g if a < b), default=0.0)
print("widest tear m (0 on a welded, rightly weighted mesh):", round(float(tear), 4))
for pb in rig.pose.bones:
    pb.matrix_basis.identity()
if saved:
    rig.animation_data.action = saved
```

Keep the same pose for every version you compare.

**Eyelid bones stay out of the automatic weights** (`references/characters.md` § Weight painting).

## Fixing joints

A joint in the wrong place (an elbow down the forearm, a hip too high) moves without touching mesh
or weights: `character-3d` with `joint_version` (a version this pipeline rigged) and
`joints` = `"name=dx,dy,dz; name=dx,dy,dz"` in metres, **x to the model's left, y up, z forward**,
at most 2 m each. The model at rest looks the same; only where the skin bends changes. Pass the
`motions` again in the same run.

## Posing a generated Rigify rig

Its limbs ship in IK, so the FK controls do nothing until flipped, with no error
(`references/characters.md` § FK and IK). And do not generate Rigify inside `change_model`: every
control bone would be exported as a joint. Use `character-3d` with `provider.rig=blender-rigify`.
