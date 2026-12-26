# Modelling for a 3D printer

Adapted from blender-kiln. How to build and repair a model so it prints. Checking and handing over
are in the finish-asset skill's `print.md`.

## The method follows the subject

- **A simple object** (turned or geometric, stylised: a bell, a block, a lathe with cut details, a
  lighthouse, a pumpkin, a windmill, a teapot): closed primitives and exact unions.
- **A stylised figure** (cartoon animal, character, mascot, from a drawing or a description):
  metaball families, then one voxel remesh (§ Figures). Supports are normal for what the picture
  shows.
- **A realistic likeness of a real person or animal from a photo: say before starting that scripted
  modelling does not reach it** (cats built from photos with metaballs and cones passed every print
  check and were unacceptable to look at). Offer a stylised figure said as such, AI generation
  repaired for print, or a model the person brings.
- **A mechanical part** (carries a load, a lid must close, a size called to the tenth): say a CAD tool
  is the right one (build123d, CadQuery, OpenSCAD). Go on only if they take it as decorative, and log
  it. Peg joints are fine: offer the test print first (rule 5).
- **A model they bring**: § A model you bring.

## What a slicer needs

- **Sealed**: every edge shared by exactly two faces.
- **Consistent normals**; a part whose volume is negative is inside out (unless it is a cavity).
- **Every part held**: on the bed, or crossing, enclosed by or within one extrusion of a held part. A
  part that starts in mid-air prints as spaghetti.
- **The object still all there**: a repair can return a perfect manifold that lost most of the object
  (Blender's MANIFOLD union did this, and the slicer sliced it happily).
- **Walls thick enough**: 0.8 mm FDM (two extrusions), 0.5 mm resin.
- **Overhangs** past 45° from vertical need supports or another orientation.

## Printable from the brief

Model for the printer from the first primitive: repairing open shells afterwards gave holes under an
exact union, a lost object under MANIFOLD, and only a 600,000-triangle voxel remesh held.

### 1. Print size
1 unit = 1 m, so 80 mm is 0.08. Every thickness below is then a real millimetre. **The asked height is
the object's, assembled** — parts printed apart included (a windmill to the tip of its top sail) —
unless the brief says otherwise; log which.

### 2. Every primitive is a closed solid
Capped cylinders, boxes, prisms, tori. No plane, circle or one-sided shell: a shell gets Solidify
(applied) at the wall thickness; a ring is a torus. **Text is not closed when converted** (a word
came out with 472 non-manifold edges): merge by distance (0.001 mm) and count 0 before using it.

### 3. One volume, never by touching faces
**Union as you go**, boolean, solver **EXACT**, part by part, counting non-manifold edges after each
and stopping at the first that is not 0. Set `material_mode = "TRANSFER"`: the default paints the
second part in the first one's material.

```python
def bad_edges(obj):
    bm = bmesh.new(); bm.from_mesh(obj.data)
    n = sum(not e.is_manifold for e in bm.edges); bm.free()
    return n

def union(base, tool, operation="UNION"):
    """Exact boolean of tool into base; the tool is removed. Returns the non-manifold edge count."""
    mod = base.modifiers.new("b", "BOOLEAN")
    mod.operation = operation
    mod.object = tool
    mod.solver = "EXACT"
    mod.material_mode = "TRANSFER"
    common.select_only([base])
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(tool, do_unlink=True)
    return bad_edges(base)

def triangulate(obj):
    bm = bmesh.new(); bm.from_mesh(obj.data)
    bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method="BEAUTY", ngon_method="BEAUTY")
    bm.to_mesh(obj.data); bm.free()

mat = common.material("M_Body", (0.6, 0.2, 0.1))
bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=0.02, depth=0.03, location=(0, 0, 0.015))
body = bpy.context.object; body.data.materials.append(mat)
bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, radius=0.018, location=(0, 0, 0.031))
top = bpy.context.object; top.data.materials.append(mat)     # overlaps the cylinder
triangulate(body); triangulate(top)
print("non-manifold after union", union(body, top))
```

That count in Blender **is not the verdict: the print check is.** Scripts read 0 while the exported
file had dozens of edges shared by three faces; one cleared them by triangulating after the unions,
another found that same step caused them and triangulated each part before. No single recipe holds:
check the print after each risky step and change one thing at a time. A difference with many cutters
that fails as one pass can pass split into a few passes.

**Or interpenetrate, then one voxel remesh**: every part enters its neighbour by at least a wall;
join; remesh VOXEL (adaptivity 0) at 0.2 mm or less and at most the thinnest feature / 8; move the
lowest vertex back to Z = 0. The cost is weight (about 900,000 triangles for a 100 mm lantern): raise
`max_triangles`, or decimate (Collapse) after.

```python
obj = common.join(common.mesh_objects())      # parts already overlap
common.select_only([obj])
obj.data.remesh_voxel_size = 0.0002           # 0.2 mm
obj.data.remesh_voxel_adaptivity = 0.0
bpy.ops.object.voxel_remesh()
common.origin_to_base(obj)
bm = bmesh.new(); bm.from_mesh(obj.data)
print("triangles", common.triangles([obj]), "non-manifold", sum(not e.is_manifold for e in bm.edges))
bm.free()
```

**A solid of revolution is the cheapest closed volume**: spin one profile (base, body, bands, roof)
round Z; one closed solid, no union.

```python
import math
def turned(name, profile, steps=64):
    """profile: [(radius, z)] bottom to top in metres; both ends capped flat."""
    bm = bmesh.new()
    verts = [bm.verts.new((r, 0, z)) for r, z in profile]
    edges = [bm.edges.new((a, b)) for a, b in zip(verts, verts[1:])]
    bmesh.ops.spin(bm, geom=verts + edges, cent=(0, 0, 0), axis=(0, 0, 1),
                   angle=2 * math.pi, steps=steps, use_merge=True)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=0)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    print(name, "non-manifold", sum(not e.is_manifold for e in bm.edges))
    mesh = bpy.data.meshes.new(name); bm.to_mesh(mesh); bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj

turned("SM_Tower", [(0.02, 0.0), (0.016, 0.06), (0.019, 0.062), (0.019, 0.066), (0.006, 0.09)])
```

Lathe traps: **close each end with a flat cap, not a point on the axis**, when anything is cut into it
afterwards (a pole re-cut by an engraving left a zero-length, non-manifold edge; let a finial end in a
small disc). **Never cut or join exactly on the lathe's edges** (windows at 45° + 90°·k on a 64-step
spin left 3 bad edges; the same half a step off, 2.8°, left 0); the same for a diamond shaft's edge on
a meridian and a cone through an octagon's corners.

**Remesh last** — for joining and carving the shape; a figure's colour parts are cut from the remeshed
solid by design, each checked closed afterwards. A boolean after a remesh left edges shared by three
faces: carve and join first, remesh once at the end, then decimate (2.35M to 250k triangles, still
passing). A part cut to fit another can leave a hidden crumb: count islands and drop them.

Parts **overlap**, never face to face or vertex to vertex (a cone and sphere sharing ring positions
read 5 bad edges in the STL while Blender counted 0: sink one 0.2 mm into the other). Coplanar faces
are where an exact union leaves slivers. **Never MANIFOLD as the join.**

### 4. Minimum thickness, while modelling
Walls 1.2 mm FDM, 0.8 mm resin; free pins, bars and handles 2 mm FDM, 1 mm resin. The check's floors
are 0.8 / 0.5 mm; the margin is there because its ray reads a slanted wall thinner. A detail the
height pushes under the minimum is thickened, and said so.

### 5. Flat base, printed apart
Lowest Z = 0 on a flat face carrying the object, origin at the bottom centre. Every part rests on the
bed or enters another.

**A part that would print in the air is printed apart**, on its best face (a lattice part with
horizontal bars printed laid flat needs no support). **Each part's print orientation is a decision,
written in the log**: zero supports first, then fewest and shortest bridges, then visible faces away
from the bed (the bed face prints flat and a relief on it is lost).

- They join by a **peg in a hole**, 0.2 mm clearance a face on FDM (a usual value, not measured here:
  say so). The **peg goes on the steadier part**, the hole in the other (a flame on its own peg drew
  *Low bed adhesion*; with the hole in the flame it stands on its whole base). A hole ending inside an
  upright part gets a 45° pointed roof.
- **A hole opening on the bed gets a 45° lead-in chamfer 0.5 mm deep**, and the bed edge of a part that
  fits into another: the first layer squashes outward ("elephant's foot") and closes the mouth.
- A tall part on a narrow foot reads *Low bed adhesion*: say it wants a brim (checked with
  `brim_mm=5`), rather than reshaping what the brief asked.
- **Each printed part is its own named object** in the model, where it sits assembled. Then
  `export_model(asset_id, version, "stl-parts")` gives a zip with one STL per object, and `"3mf"` one
  file with a separate object each (`"stl"` merges everything into one). To check a part against the
  others as separate files, give each its own asset (duplicate the model, delete the other parts in
  each, keep the same coordinates — do not recentre) and use
  `check_model(body, v, "print", assembly=["sails/v0001"])`.
- **The joint's test print**: `export_model(asset_id, version, "coupon")` makes a plate with holes at
  several clearances and a peg, at its default size. The tightest hole the peg enters is the
  clearance. Ask for that number before modelling a set of joints; working on your own, model at 0.2
  mm, write the coupon, and say the clearance is not measured. Pieces cut from the model to try a
  mechanism are called test pieces (`test_...`) and printed first: a person loading every file once
  took test rings for parts of the object.

### 6. Design out overhangs
- Undersides of eaves, caps and rims at 45° or steeper (cone, chamfer, roof pitch); grooves as V-cuts.
  What remains (top of an arch, inside of a ring) is reported with the check's overhang figure.
- **Every overhang grows out of the part below it**: its lowest edge sits on something. A 50° eave with
  no face past 45° still failed because its tip was the lowest point of the roof and every layer began
  as a new island: brace it back into the wall at 45° (a corbel) or end it there.
- **A flat ceiling is a bridge: keep it short.** Past about 10 mm, shape it as a 45° cone, pyramid or
  pointed vault. Never shorten a bridge by filling the cavity (that took 10 mm of usable depth). When
  the height is short for a cone, start the vault from a ring inside the part's own wall, so the
  ceiling steps in on it then rises at 45° (a few millimetres of bridge remain). Or split the part on a
  horizontal plane.

### 7. Relief is geometry
An STL has no colour or texture: letters, planks and frames are embossed or engraved, at least 0.6 mm
deep FDM, 0.3 mm resin, strokes at the wall minimum. The depth is the shallowest point's (a flat
cutter on a round wall cuts shallower at its sides). Relief goes on faces that print upright or facing
up: on the bed it is flattened and its grooves become small bridges. On a wall its underside is
chamfered at 45°.

**Paint regions are decided with or without a photo**: one filament, painted afterwards, means each
colour region ends on an edge a brush can follow (a 0.6 mm groove or step) and the preview gives each
region its own flat material. A region the brief does not name (a trunk, soil in a pot) gets its edge
too, listed as the person's choice to paint.

**Cut patterns as exact polygons, never on a displaced grid**: engraved diamonds on a grid kept a 0.2
mm staircase on every slanted edge, visible in a matcap close-up though every check passed.

### 8. Smooth where the picture is smooth
Shading hides facets on screen; a 0.2 mm layer does not.
- **One profile, smoothed whole**: a body and dome built apart and joined at a height left a ring.
  Smooth the joined profile over the full height.
- **Enough rings**: a facet strays from its curve by L²/8R. Keep it under 0.05 mm (12 rings on a dome
  strayed 0.26 mm and banded; 80, nothing).
- **A voxel remesh serrates sharp rims at the voxel's size** (engraved eyes came out toothed at 0.2
  mm, half as much at 0.1): join a crisp detail by exact union rather than remesh it.
- Look close, matcap: `view_model(mode="matcap", close=[...])`.

### 9. Units and visibility
Keep 1 unit = 1 m: Apollo writes the STL/3MF in millimetres. Do not leave parts hidden from render.

## Figures: metaballs, then one voxel remesh

A stylised figure's volumes melt into each other, which primitives cannot do. It is not a way to a
realistic likeness.

1. **Model ten times the size.** Metaball resolution stops at 0.005 (5 mm), far too coarse for a 100
   mm figure: build about 1 m tall (say so in the log), then **scale by print height / model height**
   before the end; every thickness rule reads ×10 while modelling.
2. **One metaball family per region** (body and head, each arm, legs, tail), so regions meant to stay
   apart do not melt. A tube is a row of elements about a quarter of their radius apart. An element
   shows a radius of **0.574 × its radius** (stiffness 2, threshold 0.6) alone; in a row their fields
   add: 0.673 × r for two, **0.715 × r** from five on. Size tubes with 0.715, lone blobs with 0.574,
   and check. A character that will be animated is one family, one skin: per-region families leave a
   groove at each limb root when it bends.
3. **Thin parts as closed meshes** (ears, horns, wing membrane, tail tip) overlapping by at least a
   wall, at rule 4's thickness once scaled.
4. **Convert, join and remesh once** at the printed 0.2 mm (0.45 mm passed on a 100 mm figure with no
   detail under 1.5 mm), then a flat cut at Z = 0 so the feet stand.

```python
def family(name, elements, resolution=0.02):
    """elements: [(x, y, z, radius)] of one region, at ten times the print size."""
    ball = bpy.data.metaballs.new(name)
    ball.resolution = ball.render_resolution = resolution
    ball.threshold = 0.6
    for x, y, z, r in elements:
        e = ball.elements.new(); e.co = (x, y, z); e.radius = r; e.stiffness = 2.0
    obj = bpy.data.objects.new(name, ball)
    bpy.context.collection.objects.link(obj)
    common.select_only([obj])
    bpy.ops.object.convert(target="MESH")
    return bpy.context.object

body = family("Body", [(0, 0, 0.3, 0.4), (0, 0, 0.55, 0.35), (0, -0.02, 0.8, 0.3)])
arm = family("Arm", [(0.15 + 0.03 * i, 0, 0.5 - 0.02 * i, 0.09) for i in range(6)])
figure = common.join([body, arm])
figure.data.transform(mathutils.Matrix.Scale(0.1, 4))          # 1 m model, printed at 100 mm
common.select_only([figure])
figure.data.remesh_voxel_size = 0.0004
bpy.ops.object.voxel_remesh()
bm = bmesh.new(); bm.from_mesh(figure.data)                     # flat feet: cut and cap at the bottom
floor = min(v.co.z for v in bm.verts) + 0.002
cut = bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:],
                             plane_co=(0, 0, floor), plane_no=(0, 0, 1), clear_inner=True)
bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=0)
bm.to_mesh(figure.data); bm.free()
common.origin_to_base(figure)
print("triangles", common.triangles([figure]))
```

5. **Colours as parts**: each colour a closed part cut from the solid by booleans in a priority order
   (black, eye white, clothes, skin); each part loses the **uncut** tool shape of those above it (never
   a piece already cut — that left zero-area slivers). Eyes, nostrils and a mouth line are flush inlays,
   at least 1.5 mm wide. Parts must not overlap: their union is the figure.
6. **Each colour is its own named object** (rule 5 above), exported with `stl-parts`; one colour alone is
   not a printable object (pupils float without the head), so judge them together: the whole model, or
   the assembly check with one asset per colour.
7. Hand over the parts, say to load all STLs together as one object with multiple parts, one filament
   per part (single-colour printer: all with the same filament), where supports go (under a snout,
   wings, elbows, a curl) and the brim for small feet. Say first that the files are one print in several
   colours, not parts to assemble.

## Like the photo, for print

A print is held and looked at from every side: it must look like the picture, not only pass.

1. The photo method applies in full (`reference-fidelity.md` § 1–5). Print changes how the volume is
   built, never how closely it follows.
2. **Read openings on their outer edge**: a carved opening shows a lit band of cut wall round the dark;
   the opening is the band's outer line. Tracing the dark gave a mouth three times too thin, eyes half
   their size.
3. **Depths come from the picture too**: the lit band gives the wall's thickness. The process minimum is
   a floor, not the value. An inner wall is an offset solved (Solidify, or bisection to 0.001 mm), not a
   radius stepped by 0.1 mm (it came out terraced).
4. **Project front details along the photo's camera**: seen from θ above, a front point appears lower.
   Cut along z cos θ + y sin θ = v (y toward the back), not straight along y (openings cut straight sat
   4.9 mm low). The outline too: at θ > 0 the top silhouette is the back of the shoulders. **A cut ends
   where the detail ends**: a cutter run through the figure engraved eyes on its back too; give each a
   depth and look at the opposite side (`views=["back"]`).
5. **Measure the face, not only the silhouette**: `check_model(..., "fidelity", azimuth, elevation)`,
   read the `face` block and overlay every round.
6. **Iterate until the gaps stop closing**, one change per round (the two-round cap does not apply). A
   change lowering the face measure by more than 0.01 is undone unless the pictures show it follows the
   photo where the measure is blind; under 0.01 is noise. On a drawing or painting the face measure
   reads paint as detail: judge silhouette and eye. A gap two rounds could not close is the method's
   limit: log it, move on; when all open gaps are limits, stop and say so (if the object was not simple
   after all, say that too). Each round costs the person an approval: say how many you expect.
7. **Colour the preview from the photo** (one material per region, sampled on a lit area), with sharp
   edges marked, or a cut reads as a staircase. After a voxel remesh the regions are gone: give each
   face the material of the nearest part before the union (BVH) and check the boundary up close.
8. **Supports are normal for what the photo shows; overhangs are designed out where nobody looks**
   (ceiling inside a hollow body, underside of a base). With openings onto the ceiling (a lantern) a 45°
   ceiling rarely fits above the highest one. Three ways, tell the person: one part with a bridged
   ceiling and supports removed through the openings (default when working alone); two parts split on a
   horizontal line the picture already has, glued; or no cavity, openings as pockets one wall deep,
   painted dark.
9. **Colours are a question for the person**: single colour means painted (groove or step as above) or a
   part per filament joined by pegs. Ask which and log it.
10. Nothing the picture does not show: unseen sides stay plain and closed, listed in the log.
11. Log every round's numbers.

## A model you bring

The model exists, made for the screen. Keep the original: duplicate the asset (`duplicate_model`) and
do the print work on the copy, never replacing the web or game version. Then walls, closed solids, parts
that print flat, the check on each.

Many models have faces that should be flat and are not, or sit a degree off, and the slicer prints
them so: `export_model(asset_id, version, "stl-flat")` makes faces within 0.3 mm of one plane exactly
flat, keeps curves, folds, 0.2 mm steps and bevels past 8°, and does not fill holes or change the
triangle list. Say what it is for, and check the print before and after.

## Smallest scale and what is not checked

See the finish-asset skill's `print.md` for the check, its `SCALE` figure and its limits.
