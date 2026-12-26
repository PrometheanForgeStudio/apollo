# Working from a reference image

Adapted from blender-kiln. **Measure the picture instead of eyeballing it**, and spend attention on
what measuring cannot settle. Every number here is a tool threshold or a method setting, never a
value to reach on a particular object. The picture is the only source of what this asset looks like.

Your **script cannot open the picture**: you look at it with `view_reference(asset_id)` and type what
you measured into the script as variables. If your harness lets you run programs on this machine, the
pixel methods below can be run yourself on the picture file (in the asset's folder of the library, see
`studio_project()`; read it, write only to a temporary folder). If not, measure by eye and say the
figures are estimates.

## Effort by asset

| Tier / use | Steps |
|---|---|
| lightweight, background prop | § 1 inventory, § 3 attachment, one comparison (§ 5) |
| balanced (default) | § 1–5, two correction rounds |
| detailed, hero asset, character | all of it, plus the extra views of § 1, each compared |
| print (any tier) | § 1–3 and § 5, rounds until the gaps stop closing (`print-modelling.md` § Like the photo); materials are one flat colour per region |

## 1. Inventory before modelling

List every detail that makes the object what it is, the part it belongs to and how parts meet
("inserted", "hooked", "welded", "resting"), and log it (`log_asset`) before the first line of
geometry. A detail with no part is a detail that will be forgotten.

```text
- handle: closed wire loop, legs INSERTED into the lid     -> SM_Lantern_Handle, on Lid
- rim: rolled lip, slightly thicker than the wall           -> Body
- vents: dark slots under the lid, all around               -> Lid
- window: glass, tint and frosting as the photo shows       -> Window (its own material)
```

**Inventory from enlarged crops**, not the whole picture: `view_reference(asset_id, crop=[left, top,
right, bottom])` (fractions from the top left corner) returns that part enlarged, with its size in
pixels and its main colours. At full size a small part reads as something it is not.

**What one picture cannot say:**

- **More views when the object deserves them** (hero asset, character, anything whose back or
  underside will be seen): ask for a side and a top view. An asset keeps **one** reference picture and
  `check_model` measures against that one; compare the other views by eye (in your harness, or with
  the person, against `view_model`). Parts no view shows are inventions: say which.
- **The real size.** A photo has no scale: ask, otherwise take the usual size and log it as an
  assumption. An unstated size drifts by tens of percent and nothing flags it. A ruler in the photo
  gives it only for what stands at the ruler's distance: a ruler in front of the object reads larger
  and makes the object read small (about 7% on a close shot).
- **The camera's elevation.** From above, every circle is an ellipse whose minor/major ratio is
  sin θ. Read θ on the widest rim you can see (no rim: the contact with the table, a stem's foot, a
  brim; none: estimate from how much of the top shows and say so). Ignoring it inflates every stacked
  disc.
- **The azimuth.** Most product photos are 3/4 views: how far the camera is turned toward the
  object's right. 0 is the front.

The photo's background seen **through** the object is not a view of its back. An opening showing white
behind it is not an opening at the back. What the picture does not show is not added: no opening, part
or ornament on a side nobody photographed. Keep it plain and closed, and list it as unseen.

## 2. Proportions

Take each part's height and width as a fraction of the whole height, read from the picture, and put
the numbers at the top of the script as variables. Count repeated elements. Measure the thickness of
thin parts too: tubes, wires and handles guessed thin and set inboard are the largest silhouette gap.

**A 3D template is better than a photo when there is one** — an AI mesh of the same photo or a scan
(`ai-generation.md`): a photo bends proportions, the template holds them. Take the profile by height
(a turned body's radius, and how far the things round it stand) in Blender on the
template asset; it changes nothing but still makes a version. **Model from the measures, never from
the template's surface**: it is faceted, smeared, and its thin parts break when reduced.

```python
import math
import numpy as np
REAL_HEIGHT = 0.30      # metres: asked, or assumed and said so
pts = np.array([tuple(o.matrix_world @ v.co) for o in common.mesh_objects() for v in o.data.vertices])
lo, hi = pts.min(axis=0), pts.max(axis=0)
scale = REAL_HEIGHT / (hi[2] - lo[2])
pts = (pts - [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]]) * scale
foot = pts[pts[:, 2] < 0.05 * REAL_HEIGHT]                  # the axis is fitted on the foot
axis = (foot[:, :2].max(axis=0) + foot[:, :2].min(axis=0)) / 2
radius = np.hypot(*(pts[:, :2] - axis).T)
BANDS = 40
for i in range(BANDS):
    z0, z1 = REAL_HEIGHT * i / BANDS, REAL_HEIGHT * (i + 1) / BANDS
    r = radius[(pts[:, 2] >= z0) & (pts[:, 2] < z1)]
    if len(r):
        print(f"z {z0:.3f}: body radius {np.percentile(r, 50):.4f}  outer {r.max():.4f} m")
```

The height must be the real one: a generated mesh is always about 1 m tall and cannot give it.

**Without a template, the picture's own pixels give proportions.** It needs a cut-out (an alpha
channel). For a turned object the profile is a lathe profile directly: take the **core width** (the
opaque run through the vertical axis), not the full width, which measures handles too. Where the axis
row is see-through (an opening on the front), take the full width there or interpolate.

```python
import bpy, numpy as np
def core_profile(path, height_m):
    """[(height_m, core_width_m)] from the bottom up. Needs an alpha channel."""
    im = bpy.data.images.load(path, check_existing=True); w, h = im.size
    px = np.array(im.pixels[:], dtype=np.float32).reshape(h, w, 4)[::-1]   # rows are bottom-up
    mask = px[..., 3] > 0.5
    rows = np.where(mask.any(1))[0]; top, bot = rows.min(), rows.max()
    cx = int(np.median(np.where(mask[rows])[1]))                          # the vertical axis
    mpp = height_m / (bot - top + 1); out = []
    for y in range(top, bot + 1):
        r = mask[y]
        if not r[cx]:
            out.append(((bot - y) * mpp, 0.0)); continue
        a = b = cx
        while a > 0 and r[a - 1]: a -= 1
        while b < w - 1 and r[b + 1]: b += 1
        out.append(((bot - y) * mpp, (b - a + 1) * mpp))
    return out[::-1]
```

**Wires, handles and bails: trace their centre line and use it as the curve.** Guessed control points
drift and miss the peak's shape.

```python
def trace_wire(path, height_m, y_from, y_to, side=+1):
    """Centre line of the outermost thin run on one side of the axis, one point per row, between two
    fractions of the height from the TOP. [(x_m from axis, z_m from base)]."""
    im = bpy.data.images.load(path, check_existing=True); w, h = im.size
    px = np.array(im.pixels[:], dtype=np.float32).reshape(h, w, 4)[::-1]
    m = px[..., 3] > 0.5
    rows = np.where(m.any(1))[0]; top, bot = rows.min(), rows.max(); mpp = height_m / (bot - top + 1)
    cx = int(np.median(np.where(m[rows])[1]))
    pts = []
    for y in range(int(top + y_from * (bot - top)), int(top + y_to * (bot - top))):
        xs = np.where(m[y])[0]; xs = xs[xs > cx] if side > 0 else xs[xs < cx]
        if not len(xs): continue
        edge = xs.max() if side > 0 else xs.min(); run = [edge]; on = set(xs)
        while (edge - side * len(run)) in on: run.append(edge - side * len(run))
        pts.append(((np.mean(run) - cx) * mpp * side, (bot - y) * mpp))
    return pts
```

Thin to every ~10th point and feed a **smooth** curve (NURBS order 3–4, or Bezier with AUTO handles)
bevelled to the measured thickness — never a poly spline, whose straight pieces read as kinks. Where
the wire meets another part the trace catches that part: stop the range above it.

### Cutting the picture out

A phone photo has no alpha, and the fidelity check refuses it (measured uncut, the table counted as
object and a score fell from 0.93 to 0.62). The person can cut it out (their phone or OS "lift
subject", or an image editor) and attach the PNG; Apollo's sprite-2d run with a transparent background
(BiRefNet) also cuts a picture out. If you run programs yourself, filling the background from the
border works unless the object has the background's colour:

```python
import bpy, numpy as np
from collections import deque
im = bpy.data.images.load(PHOTO); w, h = im.size
px = np.array(im.pixels[:], dtype=np.float32).reshape(h, w, 4)[::-1].copy()   # top row first
corner = np.median(np.concatenate([px[:4, :4, :3].reshape(-1, 3), px[:4, -4:, :3].reshape(-1, 3)]), 0)
near = np.abs(px[..., :3] - corner).max(-1) < 0.08         # loosen for a shadowed table, say so
bg = np.zeros((h, w), bool)
q = deque((y, x) for y in range(h) for x in (0, w - 1) if near[y, x])
q.extend((y, x) for x in range(w) for y in (0, h - 1) if near[y, x])
for y, x in q: bg[y, x] = True
while q:
    y, x = q.popleft()
    for Y, X in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
        if 0 <= Y < h and 0 <= X < w and near[Y, X] and not bg[Y, X]:
            bg[Y, X] = True; q.append((Y, X))
px[..., 3] = ~bg
out = bpy.data.images.new("ref", w, h, alpha=True); out.pixels = px[::-1].ravel().tolist()
out.filepath_raw = REF_PNG; out.file_format = "PNG"; out.save()
```

Look at the cut-out over a flat bright colour before trusting it: a surviving table shadow is a foot
that does not exist. Background enclosed by the object (seen through a cut) stays.

## 3. Every part attached

Measure surface to surface with a BVH: vertex-to-vertex distances overstate gaps on coarse meshes.
A part more than 0.5 mm from every other one floats. Run it before joining.

```python
from mathutils.bvhtree import BVHTree
objs = common.mesh_objects()
bpy.context.view_layer.update()
data = []
for o in objs:
    bm = bmesh.new(); bm.from_mesh(o.data); bm.transform(o.matrix_world)
    data.append((o.name, BVHTree.FromBMesh(bm), [v.co.copy() for v in bm.verts])); bm.free()
for i, (name, _, points) in enumerate(data):
    others = [tree for j, (_, tree, _) in enumerate(data) if j != i]
    if others:
        gap = min(tree.find_nearest(p)[3] for tree in others for p in points)
        if gap > 0.0005:
            print("floating", name, round(gap * 1000, 1), "mm")
```

**Contact is not insertion**: a part touching at one point passes and still reads wrong. **A part that
joins another ENTERS it**: its end runs past the surface by at least its own radius (into a hollow part,
by the wall — deeper pierces the cavity), its section unchanged, at most a small fillet where they meet.
A foot, flange or saddle only when the picture shows one. Never a flat cut resting on a curve, never a
tube flattened into a foot (it reads as a tongue). No number judges a joint: **look at every end of
every long part that touches another** with `view_model(close=[[x, y, z, size]])` (millimetres), before
you tick it in the inventory. `check_model(..., "fidelity")` also renders such ends close up (two parts
alone, flat grey, two views) and lists them in its report; it finds them only while the parts are still
separate objects, so look before joining a print into one volume.

## 4. Materials from the picture, not from memory

**One material per physical material** — the body's metal is one metal, another alloy only if the
picture shows one. Wear, patina and soot are layers within that material. One material per part makes
every part read as a different alloy. Texture sets may still be per major part (one UV atlas over many
parts starves the large ones).

Take each region's **range**, not only its median:

```python
def region_palette(path, x, y, w, h):
    """Dark / mid / light sRGB colours of a crop (x, y from the TOP-left): 10th, 50th and 90th
    luminance percentiles, each averaged over a small window."""
    im = bpy.data.images.load(path, check_existing=True); W, H = im.size
    px = np.array(im.pixels[:], dtype=np.float32).reshape(H, W, 4)[::-1]
    c = px[y:y + h, x:x + w].reshape(-1, 4); c = c[c[:, 3] > 0.5][:, :3]
    order = np.argsort(c @ np.array([0.2126, 0.7152, 0.0722])); k = max(1, len(c) // 40)
    at = lambda q: np.median(c[order[max(0, int(q * (len(c) - 1)) - k): int(q * (len(c) - 1)) + k + 1]], axis=0)
    return {q: at(q) for q in (0.1, 0.5, 0.9)}
```

Convert to linear before Principled (`uv-materials.md`). The base colour comes from the picture's own
dark, mid and light, not from a general figure about the material.

**Start from a scanned set whenever the family has one** (rust, chipped paint, galvanised metal, wood,
plaster, stone, fabric): noise makes a smear where a scan has flakes, pits, runs and chips.
`search_polyhaven(query)`, fetch it with `polyhaven.fetch` (change-asset skill, `references/blender-mcp.md` § Poly Haven); `TEXTURES["<id>"]` maps names to paths. **Look before choosing**: each set has a thumbnail at
`https://cdn.polyhaven.com/asset_img/thumbs/<id>.png?width=256&height=256`; compare it with the crop of
that region (if you cannot open links, give the person the two or three candidates). Box projection needs no UVs while building; bake to UVs before the end (glTF carries textures,
not node trees):

```python
def scanned_layer(nt, maps, scale=4.0, tint=None):
    """Nodes reading a scanned set by box projection on object coordinates. Returns colour,
    roughness and normal sockets. tint: a linear RGB to multiply the colour toward, or None."""
    maps = {k.lower(): v for k, v in maps.items()}
    tc = nt.nodes.new("ShaderNodeTexCoord"); mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (scale,) * 3
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    def tex(path, data):
        t = nt.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(path, check_existing=True)
        t.projection = "BOX"; t.projection_blend = 0.2
        if data:
            t.image.colorspace_settings.name = "Non-Color"
        nt.links.new(mp.outputs["Vector"], t.inputs["Vector"]); return t
    col = tex(maps.get("diffuse") or maps["col_1"], False).outputs["Color"]
    if tint is not None:
        mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"; mix.blend_type = "MULTIPLY"
        mix.inputs["Factor"].default_value = 1.0; mix.inputs["B"].default_value = (*tint, 1)
        nt.links.new(col, mix.inputs["A"]); col = mix.outputs["Result"]
    rough = tex(maps["rough"], True).outputs["Color"]
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(tex(maps["nor_gl"], True).outputs["Color"], nm.inputs["Color"])
    return col, rough, nm.outputs["Normal"]
```

The **base layer** matches the region's main surface, tinted toward the picture's mid; the **wear
layer** is a second set (rust, bare metal) **masked by the form** — curvature for edges, cavities for
grime — with noise only breaking the mask's border, never making it. Scale each set to the real size
(a scan covers about a metre). No set fits (polished brass, a particular alloy)? Build it procedurally
as below. Log "Poly Haven (polyhaven.com), CC0".

Procedurally, or added to a scanned base:

- **Colour, roughness and metal vary together, in the same places** — that is what reads aged:
  cavities and undersides darker, rougher, duller; edges and handled spots lighter, smoother, barer.
  Each field has its own noise (one noise driving all reads as camouflage), sharing the places of wear.
  Only the colour varying over a uniform roughness reads clean.
- **Three scales**: colour multi-octave noise (about 4 / 13 / 48 over the part) between dark and mid,
  sparse light wear toward the light; roughness its own noise over a real range; relief fine pits plus
  broad dents; cavity occlusion.
- **Add ageing one layer at a time**, the one the picture shows most, then compare.
- **Grime has a direction, faintly**: streaks run along a turned part (vertical on a lathe), which
  needs cylindrical UVs. Regular stripes read as wood grain.
- **A metal cannot be dark** (black mirror). Tarnish stays metal, darker and rougher; only thick rust,
  soot and caked dirt are non-metal, on a minority of the surface (a non-metal reflects white, so a
  metal painted mostly as patina reads grey).
- **Bare metal is one region following the form with soft edges**, never a thresholded noise.
- **Wear follows curvature by percentile on the part itself**: Cycles' Pointiness spans a narrow range
  on a coarse mesh, so a fixed threshold lands anywhere. Bake it, take the part's 90th and 99th
  percentiles as the ramp's ends, multiply by noise.

**Bake colour through an Emission shader** into a float image (a diffuse bake of a metal comes out
near-black, a byte target shifts the value) and **convert it to sRGB bytes before the end**, or it
exports nearly black (measured: linear 0.2 landed as byte 51 instead of 124). This pair works inside a
script:

```python
import numpy as np

def to_srgb_byte(float_img):
    """A byte sRGB copy of a linear float image - what the glTF exporter writes correctly."""
    w, h = float_img.size
    lin = np.array(float_img.pixels[:], dtype=np.float32).reshape(-1, 4)
    rgb = np.clip(lin[:, :3], 0, 1)
    enc = np.where(rgb <= 0.0031308, rgb * 12.92, 1.055 * np.power(rgb, 1 / 2.4) - 0.055)
    out = bpy.data.images.new(float_img.name + "_sRGB", w, h, alpha=True, float_buffer=False)
    out.colorspace_settings.name = "sRGB"
    out.pixels = np.concatenate([enc, lin[:, 3:4]], 1).ravel().tolist()
    out.pack()
    return out

def bake_base_colour(obj, mat, size=1024):
    """Bake what feeds Base Color into one image and put that image there instead."""
    common.ensure_uvs(obj); common.select_only([obj])
    nt = mat.node_tree
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    emit = nt.nodes.new("ShaderNodeEmission")
    if bsdf.inputs["Base Color"].is_linked:
        nt.links.new(bsdf.inputs["Base Color"].links[0].from_socket, emit.inputs["Color"])
    else:
        emit.inputs["Color"].default_value = bsdf.inputs["Base Color"].default_value
    nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
    img = bpy.data.images.new(mat.name + "_bake", size, size, alpha=True, float_buffer=True)
    node = nt.nodes.new("ShaderNodeTexImage"); node.image = img; nt.nodes.active = node
    bpy.context.scene.render.engine = "CYCLES"
    bpy.context.scene.cycles.samples = 16
    bpy.ops.object.bake(type="EMIT", margin=8)
    node.image = to_srgb_byte(img)
    nt.links.new(node.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    nt.nodes.remove(emit)
```

The bake writes into the active image node of **every** material on the object: give the object one
material, or give each material its own target node before baking. The script has 900 s: 1024 px is
enough while working.

- **Non-Color maps** (roughness, metallic, normal) are data and export as they are.
- **Relief ships as a normal map**: wire the height field through a Bump node, bake type NORMAL,
  tangent space, into a Non-Color float image, and connect it through a Normal Map node.
- **Glass**: smooth shell of at least 64 segments, roughness about 0.1, Principled *Coat* weight 1,
  a frost texture (sparse bright specks from high-frequency noise gathered by a broad blotch field) in
  colour and alpha. Tint, darkness and opacity from the picture: a dark smoked glass is a dark tinted
  glass, never clear by default.

Keep generated images packed (`img.pack()`): an unpacked texture renders black.

## 5. Compare

`check_model(asset_id, version, "fidelity", azimuth=A, elevation=E)` renders the model at the angle
the picture was taken from, scales it to the reference's height and returns the report and comparison
pictures. **Set the angles from the ellipses before modelling and never choose them by the score**
(picking the angle where the model scores best is circular; with a close camera take the rim nearest
mid-height). Pictures: an overlay (red: reference only, cyan: model only), a face overlay (the details
inside the outline) and a side-by-side. The report gives silhouette IoU overall and per height band,
width differences, luminance, saturation, warmth, highlights, texture detail, and the `face` details.
It needs a cut-out reference (§ 2); if it refuses the picture, tell the person. It also reads the
model's own materials and lists as gaps a metal too dark to be physical, a metallic mask in scattered
hard-edged islands (camouflage) and a metal painted mostly as non-metal. The person sees the same
report and pictures on the asset's page. It measures the version's GLB, which is what ships: an export
can change what you see (a float colour bakes black, § 4), so never judge from the script alone.

**Close the listed gaps, never push the score.** A real object scores well under a perfect IoU against
its own photo: camera, lens and light differ. A model pushed past that copies the photo's perspective
into the geometry and is worse from every other side. Fix a band whose width is off by more than 8% or
a clearly wrong part, then stop.

- A front orthographic render cannot match a high, close shot at the base: lower bands read wider than
  the photo (+7 to +12% measured). **Never narrow the base to match**: widths measured with the
  elevation are the real ones.
- Saturation, grain and shape hold across lights; **luminance and highlights depend on the unknown
  light: alarms, never targets**. Luminance off: fix the material, not the number.
- **The silhouette cannot see a face**: a carved eye is plugged by the back wall, and three pumpkins
  whose openings went from wrong to right all scored 0.902. The `face` block measures dark or
  see-through details: `offset` (+ higher, + right; a gap past 2% — check the elevation before moving
  features), then `iou`, `f`, `chamfer_mm`, and each photo detail in `features` (missing, too small,
  too large, wrong shape) plus `extra` ones. It reads a lit cut wall as body, drops thin lines, counts
  dark paint: an alarm, not a judge. Look at the face overlay, then decide by the side-by-side.
- **Openwork** (chairs, frames, lattices): a silhouette overlaps little whatever its accuracy. Compare
  width, depth and height ratios and key heights, and look.
- **Thin parts wreck band IoU**: a 2 px wire off by one pixel scores very low. Judge wires and handles
  on the overlay; trust IoU for bodies.
- **Two correction rounds at most** (three comparisons), each logged: what the numbers said, what
  changed. One material problem per round, then compare again. The cap is on **reshaping to the
  photo**; a part off-centre, out of line or sticking out is a build error, fixed at any round. For
  print the cap does not apply (`print-modelling.md`).
- After the two rounds, the review rounds go on (review-asset): compare the shape again at the end;
  a drop of more than 0.01 is undone.
- **Correct half-way**: a gap is a direction, not a dose. Move half, measure, finish.
- At the end, tick the inventory line by line, the reference next to the same part of the render.

**Optionally, the picture's own markings** (lettering, a logo, precise wear the script only imitated),
once the shape is final: propose `project_photo` and **ask the person first** (finish-asset skill). It
refuses under 0.95 fitted IoU and repaints only what the picture faces.

## 6. General rules

- Model how parts meet as the inventory says: an open loop whose legs enter a cap is not a closed ring
  on a clip.
- Round parts need enough sides up close: 16+ round a tube, 32+ round a turned body, shaded smooth.
- **Shade smooth and mark the sharp edges yourself, after the last boolean** (`topology.md` § Sharp
  edges), then look at every cut edge up close.
- Curved glass needs 64+ segments and one smooth shell, or a semi-transparent shell shows its facets as
  bands.
- **Fine detail is what reads as real**: scratches (thin lines along the part's direction), pits, edge
  nicks — never a bigger relief amplitude, which reads as lumpy cast metal.
