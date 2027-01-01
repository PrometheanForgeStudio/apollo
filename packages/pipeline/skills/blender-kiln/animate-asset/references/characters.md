# Characters

Adapted from blender-kiln (MIT). Snippets are for Blender, after the change-asset skill's setup; a rigged
model's export keeps bones, weights, clips and shape keys.

## Converting a pose to a T-pose

Free libraries rarely give a T-pose. Measured: Khronos RiggedFigure (CC-BY) -26.8° (A-pose),
CesiumMan (CC-BY) -28.2°, Blender Human Base Meshes (**CC0**) -70.8° (arms down). Converting is the
normal path: A-pose and arms-down are modelling conventions, T-pose a rigging one. T-pose suits
auto-riggers and retargeting best; an A-pose deforms shoulders a little better but needs manual work.

**The method that works**: a throwaway armature only to get **arm weights**, then rotate the
vertices yourself about the shoulder, scaled by each vertex's arm weight (that weighting is what
gives a smooth shoulder instead of a crease), then delete the armature. Set the shoulder and wrist
points from front views or slices:

Weld first: a GLB arrives with split vertices, bone heat then weights **nothing**
(seen: 0 of 5636, the script "succeeds" and the arms stay down). Put
`weld_keep_shading` from `create-asset/references/topology.md` at the top of the
script and call it on the mesh.

```python
import math
mesh = max(common.mesh_objects(), key=lambda o: len(o.data.vertices))   # welded, transforms applied
SHOULDER, ELBOW, WRIST = (0.20, 0.0, 1.32), (0.33, 0.0, 1.06), (0.46, 0.0, 0.80)  # left side; +X
HIP, NECK = (0.0, 0.0, 0.90), (0.0, 0.0, 1.40)

data = bpy.data.armatures.new("Tmp")
rig = bpy.data.objects.new("Tmp", data)
bpy.context.collection.objects.link(rig)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode="EDIT")
def bone(name, head, tail):
    b = data.edit_bones.new(name)
    b.head, b.tail = head, tail
bone("Torso", HIP, NECK)
bone("Head", NECK, (0, 0, NECK[2] + 0.3))
for side, s in (("L", 1), ("R", -1)):
    bone("Upper_" + side, (s * SHOULDER[0], SHOULDER[1], SHOULDER[2]), (s * ELBOW[0], ELBOW[1], ELBOW[2]))
    bone("Lower_" + side, (s * ELBOW[0], ELBOW[1], ELBOW[2]), (s * WRIST[0], WRIST[1], WRIST[2]))
    bone("Leg_" + side, (s * 0.1, 0, HIP[2]), (s * 0.1, 0, 0.0))
bpy.ops.object.mode_set(mode="OBJECT")
common.select_only([mesh, rig], active=rig)
bpy.ops.object.parent_set(type="ARMATURE_AUTO")
bare = sum(1 for v in mesh.data.vertices if not v.groups)
if bare > len(mesh.data.vertices) * 0.02:  # bone heat failed; the turn would silently do nothing
    raise RuntimeError(f"{bare} unweighted vertices: weld the mesh first")

dx, dz = WRIST[0] - SHOULDER[0], WRIST[2] - SHOULDER[2]
angle = -math.atan2(dz, dx)            # how far the arm is below level
for s in (+1, -1):                     # check the sign on paper before trusting it
    c, sn = math.cos(s * angle), math.sin(s * angle)
    print("turn", s, "-> wrist at", round(math.degrees(math.atan2(dx * sn + dz * c, dx * c - dz * sn))), "deg")
for side, sign in (("L", 1), ("R", -1)):
    groups = {g.name: g.index for g in mesh.vertex_groups}
    ids = [groups[n] for n in ("Upper_" + side, "Lower_" + side) if n in groups]
    pivot = mathutils.Vector((sign * SHOULDER[0], SHOULDER[1], SHOULDER[2]))
    for v in mesh.data.vertices:
        w = min(sum(g.weight for g in v.groups if g.group in ids), 1.0)
        if w < 0.01:
            continue
        v.co = pivot + mathutils.Matrix.Rotation(-sign * angle * w, 4, "Y") @ (v.co - pivot)
mesh.data.update()
world = mesh.matrix_world.copy()
mesh.parent = None
mesh.matrix_world = world
mesh.modifiers.clear()
mesh.vertex_groups.clear()
bpy.data.objects.remove(rig, do_unlink=True)
lo, hi = common.bounds([mesh])
print("wingspan", round(hi.x - lo.x, 3), "height", round(hi.z - lo.z, 3))
```

**Check: wingspan ≈ height.** It catches the three approaches that failed:
- picking arm vertices geometrically: the shoulder estimated from the widest slice lands on the
  skull of a big-headed figure (-26.8° became -56.3°);
- posing an arm bone with Euler angles: a bone's axes depend on a roll you did not set (arms at
  -87.6°, wingspan 0.88 → 0.55 m);
- the right axis with the wrong sign (-79.7°).

A CC0 body to start from: Blender's Human Base Meshes
(download.blender.org/demo/asset-bundles/human-base-meshes/, 48 MB; the person downloads it). Traps
there: entries named `realistic_body_male` are cameras; the geometry is under `GEO-…`; an appended
object can be in no collection, so invisible until linked.

## Rigging patterns

### 1. Joint orientation
All joints of a chain point the same local axis down the bone, the second axis in the bend plane.
Random orientations give unpredictable rotations, IK trouble and broken retargeting. `edit_bone.roll`
exists only in Edit Mode.

### 2. Twist bones
Without them, turning a hand 180° collapses the forearm ("candy wrapper", past 90° on a segment).
One per forearm and thigh, two for close-ups: `UpperArm → UpperArm_Twist → ForeArm → ForeArm_Twist
→ Hand`, `Thigh → Thigh_Twist → Shin → Shin_Twist → Foot`.

### 3. Control rig layers
| Layer | Does | Naming |
|---|---|---|
| Deform | drives the mesh (vertex groups) | `DEF_…` |
| Control | what an animator moves | `CTRL_…` |
| Mechanism | pole targets, twist drivers, constraints | `MCH_…` |

Deform bones used as controls get broken by animators. A game export wants deform bones only.

### 4. FK and IK
**A freshly generated Rigify rig ignores its FK controls**: every limb has `IK_FK = 0.0`, so
rotating `upper_arm_fk.L` moves nothing, with no error (0 of 370 vertices). Flip first:

```python
for n in ("upper_arm_parent.L", "upper_arm_parent.R", "thigh_parent.L", "thigh_parent.R"):
    rig.pose.bones[n]["IK_FK"] = 1.0     # 0 = IK drives, 1 = FK drives
```

IK on your own rig: a constraint on the pose bone with `chain_count`, a pole bone, and the pole
angle solved from rest (`references/animation.md`, `pole_angle`). A custom property (0 = FK,
1 = IK) drives the switch. Constraints are not exported to glTF: bake the motion to keys.

### 5. Shape keys (face)
A basic set (ARKit names): `Basis` first, `jawOpen`, `mouthSmile_L/_R`, `mouthFrown_L/_R`,
`eyeBlink_L/_R`, `browUp_L/_R`, `browDown_L/_R`.

```python
head = max(common.mesh_objects(), key=lambda o: len(o.data.vertices))
if not head.data.shape_keys:
    head.shape_key_add(name="Basis", from_mix=False)
key = head.shape_key_add(name="jawOpen", from_mix=False)
lo, hi = common.bounds([head])
chin = lo.z + (hi.z - lo.z) * 0.2       # adapt: the vertices below this drop
for i, point in enumerate(key.data):
    if head.data.vertices[i].co.z < chin and head.data.vertices[i].co.y < 0:
        point.co.z -= (hi.z - lo.z) * 0.02
print("shape keys", [k.name for k in head.data.shape_keys.key_blocks])
```

**Never change vertex order after making shape keys** (merge, delete, decimate): they break
silently. Finish the geometry first. A mesh with shape keys and an unapplied modifier exports badly.

### 6. Weight painting
`parent_set(type="ARMATURE_AUTO")` gives automatic weights. Then: no vertex with zero weight (it
stays behind), no leg vertices on the spine, `bpy.ops.object.vertex_group_normalize_all()`, at most
4 influences on mobile (8 desktop).

**Eyelid bones out of the automatic solve.** Lid bones take the skin around the eye: 2,890 of a
cat's 16,002 skin vertices, a 140° blink dragging skin up to 125 mm; a dog's whole skull bent.
Weight the skin with them switched off, then each lid shell 100 % to its bone:

```python
def weight_skin_without_lids(skin, rig, lids=("LeftEyelid", "RightEyelid")):
    """Automatic weights on the skin with the lid bones off; returns skin vertices on a lid (want 0)."""
    present = [n for n in lids if n in rig.data.bones]
    for n in present:
        rig.data.bones[n].use_deform = False
    common.select_only([skin, rig], active=rig)
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    for n in present:
        rig.data.bones[n].use_deform = True          # the shells still need them
    ids = {skin.vertex_groups[n].index for n in present if n in skin.vertex_groups}
    return sum(1 for v in skin.data.vertices if any(g.group in ids and g.weight > 0.01 for g in v.groups))

def rigid_to_bone(obj, rig, bone):
    """A separate rigid part, wholly on one bone."""
    obj.vertex_groups.clear()
    obj.vertex_groups.new(name=bone).add(range(len(obj.data.vertices)), 1.0, "REPLACE")
    for m in [m for m in obj.modifiers if m.type == "ARMATURE"]:
        obj.modifiers.remove(m)
    obj.modifiers.new("Armature", "ARMATURE").object = rig
```

### 7. Spine
At least three spine bones plus the chest for a believable bend. Keep volume at extreme poses with a
Corrective Smooth modifier (not exported: bake to shape keys) or corrective shape keys.

### 8. Root motion
A `Root` bone at (0, 0, 0) on the ground, aligned to the world, carries locomotion. A root at hip
height breaks ground calculations in engines. (The preset clips move `Hips`; `_loop` clips are in
place.)

### 9. Retargeting (Mixamo or a library onto your rig)
Mappable bone names; the same rest pose (T to T); Blender's bone mapping or an add-on. In Apollo the
presets do this for kiln-named humanoids; anything else is the person's work.

### 10. Bone collections (Blender 4+, replaces bone layers)
```python
arm = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE").data
for prefix in ("DEF", "CTRL", "MCH"):
    col = arm.collections.get(prefix) or arm.collections.new(name=prefix)
    for b in arm.bones:
        if b.name.startswith(prefix + "_"):
            col.assign(b)
    if prefix == "MCH":
        col.is_visible = False
```

### 11. Layered actions (4.4+)
`bpy.data.actions.new` then assigning it leaves an empty action (no slots, no layers), and
`action.fcurves` no longer exists. Let `keyframe_insert` build the structure and walk
layers → strips → `channelbag(slot)` (`references/animation.md` § Keys by script).

### 12. Modes
`edit_bones` (Edit) and `pose.bones` (Pose) differ; roll only in Edit; constraints on pose bones;
keying shape keys needs Object; call `bpy.context.view_layer.update()` after changes.

### 13. Corrective shape keys
A key driven by a joint's rotation, e.g. `max(0, rot - 0.5) * 2` past 30°, fixes a collapsing
shoulder. Drivers are not exported to glTF: key the shape in each clip instead.

## Anti-patterns

| # | Mistake | Consequence | Instead |
|---|---|---|---|
| 1 | Random joint orientations | unpredictable IK, broken retargeting | one axis convention |
| 2 | No twist bones | candy wrapper | 1-2 per arm and leg segment |
| 3 | Deform bones as controls | broken rig | DEF / CTRL / MCH |
| 4 | Root at the hips | broken ground math | root at the origin |
| 5 | Vertex order changed after shape keys | keys broken | finish the mesh first |
| 6 | Over 4 influences (mobile) | GPU artefacts | limit and normalise |
| 7 | Armature scale ≠ 1 | deformed on export | apply scale before rigging |
| 8 | Deform flag off on a bone that should move skin | orphan vertices | check flags |
| 9 | Spaces or accents in bone names | export trouble | `CamelCase` or `snake_case` (hyphens are fine) |
| 10 | No weight normalisation | floating vertices | normalise after painting |

## Export traps
- **Critical.** FBX has no explicit bind pose: engines use the rest pose, so the rest pose must be
  the T-pose (`bpy.ops.pose.armature_apply` before export, if you posed it). Unity silently drops
  weights under 0.01: limit to 4, normalise, check again. Joint limits are not exported to glTF:
  recreate them in the engine.
- **Important.** Mobile GPUs take about 75 bones per draw call (aim 50-65; 150+ desktop). A clavicle
  alone deforms a shoulder badly: add a shoulder bone taking 30-50 % of the upper arm's turn. Unity
  Humanoid retargets automatically but imposes its structure and names (`bone_names=unity`); Generic
  keeps the rig and suits creatures.
- **Watch.** FBX axis conversion can add a root turned -90°: check in the engine. Engines compress
  clips: loosen compression on root motion. Never animate bone scale (shear), except squash.
- A skinned mesh parented under its armature exports as a child of that node, which the glTF
  validator reports (`NODE_SKINNED_MESH_NON_ROOT`). After weighting, move skins to the scene's root,
  keeping the Armature modifier:

```python
for o in common.mesh_objects():
    if o.parent and o.parent.type == "ARMATURE" and o.parent_type == "OBJECT" and o.find_armature():
        world = o.matrix_world.copy()
        o.parent = None
        o.matrix_world = world
```

- glTF: without only-deform export, every control bone ships as a joint (Rigify: 865 joints / 255 kB
  against 319 / 98 kB). The exporter binds unweighted vertices to a fake `neutral_bone` and the file
  validates: run the validator **before** export, on the script's scene. Automatic weights skip
  separate parts (a belt, a pouch).

## Validator

End a rigging script with this (6 of 6 seeded defects found):

```python
import re

def validate_character_rig(rig):
    out, arm = [], rig.data
    if any(abs(s - 1.0) > 0.001 for s in rig.scale):
        out.append("CRITICAL armature scale is not 1: apply it")
    roots = [b for b in arm.bones if not b.parent and b.use_deform]   # control rigs have several others
    if len(roots) > 1:
        out.append(f"CRITICAL {len(roots)} deforming root bones: {[b.name for b in roots]}")
    elif roots and roots[0].name not in ("Root", "root", "Hips"):
        out.append(f"note: root bone is {roots[0].name!r}")
    deform = sum(1 for b in arm.bones if b.use_deform)
    if deform > 75:
        out.append(f"IMPORTANT {deform} deform bones; mobile takes about 75")
    if len(arm.bones) > deform * 2:
        out.append(f"note: {len(arm.bones)} bones for {deform} deforming; all are exported")
    for b in arm.bones:
        if re.search(r"[^a-zA-Z0-9_.\-:]", b.name):
            out.append(f"note: bone {b.name!r} has special characters")
    for child in common.mesh_objects():
        if child.find_armature() != rig and child.parent != rig:
            out.append(f"CRITICAL mesh {child.name!r} is not bound to the rig")
            continue
        if child.parent_type == "BONE":
            continue
        most = max((len([g for g in v.groups if g.weight > 0.01]) for v in child.data.vertices), default=0)
        if most > 4:
            out.append(f"IMPORTANT {child.name}: {most} influences on a vertex (mobile 4)")
        loose = sum(1 for v in child.data.vertices if not any(g.weight > 0 for g in v.groups))
        if loose:
            out.append(f"CRITICAL {child.name}: {loose} vertices without weight, they will stay in place")
        extra = [m.name for m in child.modifiers if m.type not in ("ARMATURE", "CORRECTIVE_SMOOTH")]
        if child.data.shape_keys and extra:
            out.append(f"note: {child.name}: shape keys with unapplied modifiers {extra}")
    return out

for rig in [o for o in bpy.context.scene.objects if o.type == "ARMATURE"]:
    for line in validate_character_rig(rig) or ["rig: no problem found"]:
        print(line)
```

## An animated creature

What sessions on cartoon cats, dogs, owls and a walking corgi settled.

**One skin.** The body is one family of overlapping volumes or metaballs, one voxel remesh. Not one
mesh per region (that is the print rule): on a skin that bends it leaves a groove at every junction.
A cat of 555 metaballs and one remesh at 1.1 mm folded nowhere in its two clips. Eyes, nose, mouth
and eyelids stay separate objects, each 100 % to one bone.

**Charm** (build all four on a cartoon creature unless told otherwise; nobody asks, everybody likes):
- a big head and big eyes with highlights: a cat's eyes 34 mm on a 0.40 m figure, 60 % of their
  depth out of the skin, two emissive highlights each, lit from the same side;
- **real eyelids** on round eyes that stand out (not on flat painted ones, see below): one upper
  lid per eye, a cap at 1.085 × the eye's radius, 1.2 mm thick, its own bone under `Head`. Blink by
  turning the bone, not a shape key. Measure the closing sign. Open, keep the lid high (low reads
  grumpy);
- a blink: 3 frames closing, 1 held, 4 opening at 24 fps; one per 64-frame walk, two or three in a
  4 s idle, a double among them;
- cheeks sunk into the skull (stuck on, they read detached), a touch of pink; paw pads, a big one
  and four toes, the creature standing on them (put the lowest point back at Z = 0), checked in
  matcap after any reprojection.

**Retopology: QuadriFlow first, then weights.** Do it without being asked: a voxel skin does not deform well. Merge first:
straight out of the modifier QuadriFlow cancels with "needs to be manifold" although no bad edge
shows.

```python
skin = max(common.mesh_objects(), key=lambda o: len(o.data.vertices))
common.select_only([skin])
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.mesh.remove_doubles(threshold=1e-5)
bpy.ops.object.mode_set(mode="OBJECT")
bpy.ops.object.quadriflow_remesh(mode="FACES", target_faces=16000, use_mesh_symmetry=True, seed=0)
print("faces after", len(skin.data.polygons))
```

QuadriFlow takes 49-69 % off every crease (dog, crease length in cm, voxel → QuadriFlow → loops by
hand: neck turned 63.8 / 30.9 / 26.5; neck down 54.1 / 22.3 / 10.7; armpits 111 / **56.1** / 68.3;
hips 102.8 / **43.2** / 49.3; tail root 14 / **4.4** / 6.3). It never puts loops at shoulders or
nape; hand-built cages came out mixed (a knee +69 % worse). **Weights matter more than loops**: pose
at fixed angles (shoulder and hip 30°, elbow and knee 75°, neck 30° down, tail 50° aside), measure
(`references/rig-pipeline.md` § Check the rig), and in order: the validator and dead bones; no skin
on a lid bone; a folding joint: smooth its weights in its zone (15 passes worked; hand-drawn ring
weights were worse); only then loops by hand, decided by the same poses. **Still open: the inner
elbow** pressing through itself on a lifted fore paw (187 mm² on a cat): say so in any walking
creature's hand-over, with its figure. Poles at a limb's junction ring are unavoidable.

**Matcap before delivery, mandatory.** Colour hides a skin's faults and every number can pass on a
skin that looks wrong. `view_model(asset_id, version, views=["q1","q3","front","top","under"],
mode="matcap", close=[...])` with close-ups at nape, belly, each shoulder, tail root, ear base and
face. Name what you left on purpose.

## A stylised humanoid (mascot, chibi)

Everything in the creature section (one metaball skin, QuadriFlow, auto-rig, presets), plus:

**Hair: locks, never a shell.** A smooth shell reads as a helmet, cones on it as horns. A thin cap
(solidified 10 mm), edge high on the forehead, above the ears, **low at the nape**, then about 25
**chunky** locks: width about 0.4 × head radius at the root (80 mm on a 200 mm head), half as thick,
width held then rounded near the tip (`(1 - t**1.8)**0.6`; thin linear tapers read as straw), tubes
of 8 sides and 10 segments lying on the head's ellipsoid from the crown, lifting and flicking at the
tip: 5 bangs swept one way, 3 per side over the ears, 8 at the back, 5 on the crown, and **one
signature lock** for the silhouette. Two tones, under-locks darker. Goggles or a band go on the
hair's ellipsoid at a fixed radius, not ray-cast onto locks.

**Face and hands.** Eyes with an iris in the lower half; brows a short bent tube, outer end higher,
hair colour a shade darker; mouth an open smile (lower half of a flat ellipsoid sunk in the skin,
46 × 32 mm on a 200 mm head, tongue low; small with the tongue at the edge reads as sticking out);
nose small (16 mm; 24 stuck out in profile); hands a flat palm and a thumb capsule pointing forward
and up, kept apart (mittens read as stumps).

**Clothes and props on a rigged body.** A garment lying on the body (apron, bib) is **projected**:
a grid over its front outline, each point ray-cast onto the skin, lifted 6 mm, solidified. Cuffs and
bands: a ring whose radius is ray-cast from the front (from above it hit the head: a 0.6 m ring),
one object per limb. **Any separate part gets 100 % of the bone nearest its centre**: right for head
parts, wrong for anything across a joint (an apron went rigid on the spine). Give those the skin's
weights, then keep only the region's bones (apron: hips to neck; sleeve: shoulder to forearm; boot
cuff: up-leg to foot), 4 at most, normalised:

```python
def take_skin_weights(part, skin, rig, allowed):
    """Skin's weights onto `part`, limited to the bones in `allowed`."""
    part.vertex_groups.clear()
    for g in skin.vertex_groups:
        part.vertex_groups.new(name=g.name)
    mod = part.modifiers.new("weights", "DATA_TRANSFER")
    mod.object, mod.use_vert_data, mod.data_types_verts = skin, True, {"VGROUP_WEIGHTS"}
    mod.vert_mapping = "POLYINTERP_NEAREST"
    mod.layers_vgroup_select_src, mod.layers_vgroup_select_dst = "ALL", "NAME"
    common.select_only([part])
    bpy.ops.object.modifier_apply(modifier=mod.name)
    for g in [g for g in part.vertex_groups if g.name not in allowed]:
        part.vertex_groups.remove(g)
    common.select_only([part])
    bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4)
    bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL", lock_active=False)
    if not any(m.type == "ARMATURE" for m in part.modifiers):
        part.modifiers.new("Armature", "ARMATURE").object = rig
```

A prop in the hand: modelled in the T-pose so it reads right with the arm down (a hammer's handle
along Y, head along X), 100 % to the hand.

**Blink on flat eyes: squash, not a lid.** A lid over a flat eye bulges and floats ("on a
l'impression qu'elles volent"). Build highlights as their own objects (`…ShineL`). Pass the eyes as
`lids` to the auto-rig; then, since bones may not be renamed, **add** `LeftEye`/`RightEye` bones and
move the weights to them, with a child `LeftEyeShine`/`RightEyeShine` for the highlights:

```python
rig = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
def add_bone(name, head, parent):
    common.select_only([rig])
    bpy.ops.object.mode_set(mode="EDIT")
    b = rig.data.edit_bones.new(name)
    b.head, b.tail = head, (head[0], head[1], head[2] + 0.03)
    b.parent = rig.data.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")

def to_bone(obj, bone):
    obj.vertex_groups.clear()
    obj.vertex_groups.new(name=bone).add(range(len(obj.data.vertices)), 1.0, "REPLACE")

# fill in the object names inspect_model gave
for side, eye_name, shine_name in (("Left", "SK_EyeL", "SK_ShineL"), ("Right", "SK_EyeR", "SK_ShineR")):
    eye, shine = bpy.data.objects.get(eye_name), bpy.data.objects.get(shine_name)
    if not eye:
        print("no object", eye_name)
        continue
    lo, hi = common.bounds([eye])
    centre = rig.matrix_world.inverted() @ ((lo + hi) / 2)
    add_bone(side + "Eye", centre, "Head")
    to_bone(eye, side + "Eye")
    if shine:
        add_bone(side + "EyeShine", centre, side + "Eye")
        to_bone(shine, side + "EyeShine")
```

Then `animate-3d` with `blink: "yes"`.

**Design sheet first**, in the log, before the first metaball (the one built without it came out a
plain child): role and **one signature shape** for the silhouette; 3 to 5 colours with roles (skin,
main garment, secondary, accent, metal or light), from the brand if there is one; costume in layers
with **four materials at least**; a prop or accessory that says the role; **three finishes at
least** (cuffs, buckle, stitching, bow, emblem). Show it to the person before building when they are
there.

**Review rounds** (review-asset skill): **five at least**, until none of these is seen. Each round:
front, both three-quarters, side, back and a head close-up, in the rest pose. Does the hair read as
hair from back and side (not helmet, horns, straw, bald nape)? Does anything float or stick out (a
lid, a nose in profile, a strap)? Do hands read as hands, the mouth as a smile? Is every accessory
big enough at display size? Is the silhouette recognisable from the front without colour? Does every
line of the design sheet show? Then matcap at rest (and ask the person to check mid-walk). A mascot
took 27,300 triangles, mostly hair and face: report it, keep it.

## Retopology tools
| Tool | For |
|---|---|
| QuadriFlow (`quadriflow_remesh`) | voxel skin → quads, the first step for a creature |
| Voxel remesh | quick prototyping |
| Quad Remesher (paid), InstantMeshes (free) | the person's own tools |

## Other auto-riggers (the person's own)
Mixamo (free web, Adobe account, ~2,500 clips), AccuRIG (free desktop, better hands), Auto-Rig Pro
(paid). Upload and download are theirs; bring the result back with `import_project_model`.
