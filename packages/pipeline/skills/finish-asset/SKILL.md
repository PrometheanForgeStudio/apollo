---
name: finish-asset
description: Get an approved model ready to use in Apollo - export (glb, fbx, usdz, stl, 3mf), 3D print, AR, colour finishes, variations, Poly Haven textures, or several assets in turn.
---

# Finish an asset

## Rules
- Finish only a model that was reviewed (review-asset) and that the person is happy with.
- Never spend money. Never overwrite or remove anything without asking.
- Check the licence in `show_asset` before export. Report any warning; the person decides.
- One asset at a time.

## Export
1. `show_asset(asset_id, version)`.
2. `export_model(asset_id, version, format)`:

| Use | format | Keep in mind |
|---|---|---|
| Web, Godot, general | `glb` | the only one that carries finishes |
| Unity, Unreal | `fbx` | check materials in the engine |
| AR on Apple devices | `usdz` | textures in PNG or JPEG |
| AR on Android, web viewers | `glb` | |
| 3D print | `stl` or `3mf` | STL is shape only, no colour |

3. Say what was exported and what you could not verify. You have not opened it in the engine.

## 3D print
1. Read `read_skill("finish-asset", "references/print.md")`.
2. `check_model(asset_id, version, "print")`.
3. If it fails, fix with `change_model`, check again.
4. Export only after it passes, or tell the person exactly what still fails.

## AR
- Check the real size in metres: AR shows it life size. Base at Z = 0.
- Keep textures modest (1k to 2k). Export `usdz` and `glb`.

## Finishes (same shape, other colours, one GLB)
1. Find the material names: print them in a script and `read_script_log`. A wrong name is refused and the
   error lists the right ones.
2. `add_finishes(asset_id, version, finishes=[{"name": "Walnut", "materials":
   {"M_Wood_Pine": [0.38, 0.25, 0.16]}}])`. Colours are ordinary **sRGB** (screen colours), 0 to 1, not the
   linear values of a script. At most 16 finishes; names unique; `Original` is reserved.
3. This makes a new version. `view_model` it and check `show_asset`.
4. A finish changes colour only. On a textured material it tints the texture. Put all
   finishes in one call: a model that has finishes cannot get more. Another shape is a variation.

## Variations
1. `duplicate_model(asset_id, version, name)`.
2. Change the copy with `change_model`. The original stays as it is.
3. Keep the same scale, naming and material palette across a family.

## Textures from Poly Haven (CC0, free)
1. `search_polyhaven(query, "textures")`. Show the person a few choices.
2. Read `read_skill("finish-asset", "references/texturing.md")`.
3. `change_model(asset_id, version, script, textures=["<id>:1k"])`. The files are downloaded
   after the person approves; the script finds their paths in `TEXTURES["<id>"]`.
4. Note "Poly Haven (polyhaven.com), CC0" in your answer and on the note thread.

## Printing and pictures
- `export_model(..., "stl-flat")` flattens faces that should be flat before printing.
- `export_model(..., "coupon")` makes a test print that measures the printer's joint clearance.
  Suggest printing it before anything with pegs and holes.
- `project_photo(asset_id, version)` puts the reference picture's lettering or wear onto a model
  that already matches it. It refuses when the outlines differ: fix the shape first.

## A model from Poly Haven
`search_polyhaven(query, "models")`, then `create_model` with `textures=["<id>:1k"]` and a script
that runs `bpy.ops.import_scene.gltf(filepath=TEXTURES["<id>"]["gltf"])`. It is downloaded only
after a person approves. Credit Poly Haven when you show its results.

## Several assets (batch)
1. List them first with size, style and shared palette, and agree the list.
2. Finish one completely (create, approve, look, review) before the next.
3. Reuse the same helper functions and material values in every script.
4. Each script still needs its own approval. Do not queue many unseen models.
5. At the end, report each asset: version, state, what is still open.
