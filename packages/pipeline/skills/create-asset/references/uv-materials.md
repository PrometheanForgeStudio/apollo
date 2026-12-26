# UVs and materials

Adapted from blender-kiln.

## UVs

Flat colours need no care. Textures and bakes need UVs.

### Seams
- Hidden places: under arms, inner legs, behind ears, undersides.
- Natural contours: clothing seams, metal/fabric junctions, material changes.
- Hard surfaces: seams on the sharp edges (they should coincide).
- Never in the middle of a visible flat surface.

### Unwrap
`common.ensure_uvs(obj)` unwraps only a mesh that has no real UVs. To redo them (angle in
**radians**: 66.0 would ask for 66 rad):

```python
for o in common.mesh_objects():
    common.select_only([o])
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=1.152, island_margin=0.02, scale_to_bounds=True)
    bpy.ops.object.mode_set(mode="OBJECT")
```

Turned parts (bottles, posts, lamps) need **cylindrical UVs** (u around, v along the height): Smart
UV Project scatters islands, so grain and streaks run every way.

```python
import math
def lathe_uvs(obj):
    """u round the Z axis of the object, v up its height."""
    me = obj.data
    layer = me.uv_layers.active or me.uv_layers.new(name="UVMap")
    zs = [v.co.z for v in me.vertices]
    z0, height = min(zs), max(max(zs) - min(zs), 1e-9)
    for p in me.polygons:
        points = [me.vertices[me.loops[i].vertex_index].co for i in p.loop_indices]
        angles = [math.atan2(c.y, c.x) for c in points]
        wraps = max(angles) - min(angles) > math.pi        # the face crosses the seam
        for i, c, a in zip(p.loop_indices, points, angles):
            if wraps and a < 0:
                a += 2 * math.pi
            layer.data[i].uv = (a / (2 * math.pi) + 0.5, (c.z - z0) / height)

lathe_uvs(common.mesh_objects()[0])      # the turned part; unwrap flat caps apart
```

### Check them
`check_model(asset_id, version, "uv")` after any unwrap, before a texture is baked, and on a model
brought in. Per mesh: share of the 0–1 tile **used**, **overlap** (texels two faces share),
**stretch** (surface whose texel density is off the median more than 2× in area), **collapsed**
(faces whose UVs shrank to nothing: a texture smears there), **flipped** (mirrored islands: a normal
map reads reversed). It **FAILs** on a textured mesh without UVs or with collapsed UVs past 1% of the
surface, and **warns** on overlap past 2%, stretch past 10%, flipped past 2%, or UVs outside 0–1.
Overlap is fine for a tiled or mirrored material, wrong for a bake. On flat colours those warnings
change nothing.

Examples measured: two eyes made of two spheres in one object share UVs (overlap 100%, fine unless
baked); a Smart-UV'd skin once came out with 1.7% of its surface on collapsed UVs, and nobody had
looked.

### Density, packing
| Platform | Texel density | Texture |
|---|---|---|
| Mobile / web | 5–10 px/cm | 1k–2k |
| Console / PC | 10–20 px/cm | 2k–4k |
| Cinematic | 20+ px/cm | 4k+ |

Uniform density across the asset. Margin between islands: 4–8 px at 2k, 8–16 px at 4k. Use more than
85% of the square. Powers of two. **One UV tile** (no UDIM): glTF cannot carry UDIM.

## PBR materials

Principled BSDF only, metallic/roughness workflow.

| Parameter | Notes |
|---|---|
| Base Color | albedo, no lighting baked in |
| Metallic | usually 0 or 1 |
| Roughness | 0 mirror, 1 fully rough |
| Normal | tangent space, non-color data |
| Emission | above 1.0 it blooms (glTF emissive strength) |

In a script, colours are **linear** RGB. An sRGB value s (a screen colour) converts as `s/12.92` if
s <= 0.04045, else `((s+0.055)/1.055)**2.4`. `add_finishes`, on the other hand, takes sRGB.

A material with scanned maps (fetched with `polyhaven.fetch` (change-asset skill, `references/blender-mcp.md` § Poly Haven); see the finish-asset skill's
`texturing.md`). Data maps must be Non-Color:

```python
def create_pbr_material(name, color=None, normal=None, rough=None, metallic=0.0,
                        roughness=0.5, base=(0.8, 0.8, 0.8)):
    mat = common.material(name, base, roughness, metallic)
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")

    def image(path, data):
        node = nt.nodes.new("ShaderNodeTexImage")
        node.image = bpy.data.images.load(path, check_existing=True)
        if data:
            node.image.colorspace_settings.name = "Non-Color"
        return node.outputs["Color"]

    if color:
        nt.links.new(image(color, False), bsdf.inputs["Base Color"])
    if rough:
        nt.links.new(image(rough, True), bsdf.inputs["Roughness"])
    if normal:
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nt.links.new(image(normal, True), nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    return mat
```

**ORM packing**: occlusion in R, roughness in G, metallic in B, one texture (glTF and Unreal).

## Common values (linear)

| Material | Base colour | Metallic | Roughness |
|---|---|---|---|
| Oak | (0.45, 0.28, 0.14) | 0 | 0.6–0.8 |
| Pine | (0.6, 0.45, 0.25) | 0 | 0.5–0.7 |
| Steel | (0.55, 0.55, 0.55) | 1 | 0.3–0.5 |
| Gold | (1.0, 0.77, 0.34) | 1 | 0.2–0.4 |
| Rusted metal | (0.45, 0.25, 0.12) | 0.7 | 0.7–0.9 |
| Stone | (0.5, 0.48, 0.45) | 0 | 0.8–0.95 |
| Leather | (0.35, 0.2, 0.1) | 0 | 0.5–0.7 |
| Fabric | any | 0 | 0.8–1.0 |
| Plastic | any | 0 | 0.3–0.5 |
| Glass | (0.95, 0.95, 0.95) | 0 | 0–0.1 |

With a reference image, its colours win over this table. A metal's base colour is its reflectance and
**cannot be dark**: darkened, it becomes a black mirror. Make it rougher instead.

## What survives export

- **Kept:** base colour, metallic, roughness, normal map, emission, image textures.
- **Lost:** Noise, Voronoi, Wave, Color Ramp, procedural bump, mix-shader blends, subsurface, toon
  shading, displacement, a separate ambient-occlusion map.
- glTF has no bump: relief ships as a normal map or as geometry. Bake procedural looks into images
  (`reference-fidelity.md` § 4).
- A float image baked as base colour exports nearly black: convert it to an 8-bit sRGB image first.

## Texture size per use

| Use | Base colour | Normal | ORM | Emissive |
|---|---|---|---|---|
| Web | 512–1024 | 512–1024 | 512 | 512 |
| Mobile | 1024 | 1024 | 512–1024 | 512 |
| Console / PC | 2048–4096 | 2048–4096 | 1024–2048 | 1024 |
| Film | 4096–8192 | 4096–8192 | 4096 | 2048 |

Web files: JPEG for base colour, PNG for normal maps, WebP to shrink both
(`export_model(..., "web")` writes WebP textures and Draco meshes).
