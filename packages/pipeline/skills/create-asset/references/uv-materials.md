# UVs and materials

Adapted from blender-kiln.

## UVs
- Flat colours need no care. Textures need UVs: `common.ensure_uvs(obj)` makes them only when
  the mesh has none.
- To redo them: select all in edit mode, `bpy.ops.uv.smart_project(angle_limit=1.152,
  island_margin=0.02)`. The angle is in **radians**.
- Turned parts (bottles, posts) read best with cylindrical UVs.
- Then run `check_model(asset_id, version, "uv")`. Fix collapsed UVs. Overlap is fine for a
  tiled texture, wrong for a baked one.

## Materials
- One material per physical material, not per part. Use Principled BSDF only.
- Base Color in a script is **linear** RGB. An sRGB value s converts as
  `s/12.92` if s <= 0.04045 else `((s+0.055)/1.055)**2.4`.
- A metal's base colour cannot be dark: it becomes a black mirror. Make it rougher instead.

| Material | Base colour (linear, approx.) | Metallic | Roughness |
|---|---|---|---|
| Wood | (0.33, 0.17, 0.06) | 0 | 0.5-0.8 |
| Steel | (0.55, 0.55, 0.55) | 1 | 0.3-0.5 |
| Gold | (1.0, 0.77, 0.34) | 1 | 0.2-0.4 |
| Stone | (0.3, 0.28, 0.25) | 0 | 0.8-0.95 |
| Leather | (0.12, 0.05, 0.02) | 0 | 0.5-0.7 |
| Fabric | any | 0 | 0.8-1.0 |
| Plastic | any | 0 | 0.3-0.5 |

With a reference image, its colours win over this table.

## What survives export
- Kept: base colour, metallic, roughness, normal map, emission, image textures.
- Lost: Noise, Voronoi, Wave, Color Ramp, procedural bump, subsurface, toon shading,
  displacement, a separate ambient-occlusion map.
- glTF has no bump: relief ships as a normal map or as geometry.
- A baked float image must be converted to an 8-bit sRGB image before it is used as base
  colour, or it exports nearly black.

## Texture size
Web and mobile 1k. Desktop 2k. 4k only for a hero asset when asked. Powers of two.
