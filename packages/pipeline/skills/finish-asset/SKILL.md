---
name: finish-asset
description: Get an approved model ready to use - optimise a heavy one, texture it, export or convert (glb, fbx, usdz, stl, 3mf, LODs, web copy), publish to the game, 3D print, AR, colour or material finishes, variations, photo detail, Poly Haven, or several assets in one batch.
---

# Finish an asset

## Rules
- Finish a model that was reviewed (review-asset) and that the person is happy with.
- Never spend money. Never remove a watermark or attribution. Never overwrite or remove anything
  without asking: every change here is a new version or a new file beside the model.
- Never destroy detail without asking: a reduction is a proposal the person sees before it is kept.
- Check the licence in `show_asset` before export. Report any warning; the person decides.
- One asset at a time, except in a batch the person asked for.
- Reply in the person's language.

## Order
1. Texture (if it needs it): `references/texturing.md`. Do it before the last review.
2. Finishes and photo detail.
3. Optimise if the target asks: `references/optimize.md`.
4. Export or publish: `references/export.md`.
5. Print: `references/print.md` (its own checks; optimising is skipped).

## Export
`export_model(asset_id, version, format)`, one of:

| Use | format | Keep in mind |
|---|---|---|
| Web, Godot, general | `glb` | the model as it is; opens in Mac Quick Look when it has no Draco or WebP |
| Web site, smaller | `web` | WebP textures and Draco meshes: the loader needs a Draco decoder |
| Unity, Unreal | `fbx` | rebuild materials in the engine |
| AR on Apple devices | `usdz` | default finish only, one clip |
| AR on Android, web viewers | `glb` | |
| 3D print | `stl`, `3mf` | geometry only; 3mf keeps parts apart |
| Print with flat faces made flat | `stl-flat` | see print.md |
| Print, one file per part | `stl-parts` | zip, one STL per object |
| Printer clearance test | `coupon` | see print.md |
| Distance levels | `lods` | zip: full, half and quarter triangles |
| Web, meshopt | `meshopt` | loader needs a meshopt decoder |
| Web, GPU textures | `ktx2` | loader needs meshopt and a KTX2 transcoder |
| Is the file valid glTF | `check_model(..., "gltf")` | Khronos validator |
| Keep working in Blender | `blend` | |
| Several targets at once | `bundle` with `formats=[...]` | one zip with a sheet of uses and licences |

Say what was exported, its size, its triangles, its licence, and what you could not verify (you
have not opened it in the engine, on a phone, or in a slicer unless a check did).
`publish_asset(asset_id, version)` puts a packaged version into the game folder; it asks the
person, and outside Apollo's own chat they use the Publish button on the asset's page.

## AR
- AR shows real size: check metres with `inspect_model`. Base at Z = 0.
- Textures 1k to 2k. Export `usdz` for Apple, `glb` for Android; the asset's page can show a QR
  code to open them on a phone on the same network.
- Limits: the phone plays **one** animation in a loop (the model's first or active clip), shows
  **one** finish (the default), and has no notes or measures. Several clips to show in AR means a
  version per clip.

## Finishes (same shape, other materials, one GLB)
1. `inspect_model(asset_id, version)` for material names.
2. `add_finishes(asset_id, version, finishes=[{"name": "Walnut", "materials":
   {"M_Wood_Pine": [0.38, 0.25, 0.16]}}])`. Colours are **sRGB** (screen colours), 0 to 1, not
   the linear values of a script. Instead of a colour a material may take
   `{"color": [...], "roughness": 0.3, "metallic": 1.0}`, each optional. At most 16; names unique;
   `Original` is reserved. A wrong material name is refused and the error lists the right ones.
3. It makes a new version: look at it, check `show_asset`, and `log_asset` the names and materials.

A colour finish on a textured material tints the texture. Finishes a model already has are kept;
one of the same name is replaced.

Different textures per finish (oak, walnut): make them in Blender, see
`references/export.md` § Finishes by script.

Finishes live only in GLB (and `web`, `lods`). FBX, USDZ and print files carry the default look.
A finish needs the same geometry and UVs; other geometry is a variation.

## Variations
A variation is its own asset, so the original never moves. For several at once,
`make_variations(asset_id, version, [{"name", "change"}])` makes the copies and pins each change as
its first note (open notes are carried over); then work through each in Blender (change-asset skill). Step by step:
1. Ask for each: what changes (words), its name, what it is for (game, web, AR, print: the budgets
   follow).
2. `duplicate_model(asset_id, version, name)`; wait until it has a version (`show_asset`).
3. Change the copy in Blender and import it with its `asset_id`. Keep scale, naming and palette across the family.
4. Open notes stay on the original: copy the ones that apply with `add_note`.
5. Make the same outputs as the original, unless told otherwise. `log_asset` on the copy where it
   came from, so its licences are not forgotten.

## Photo detail
`project_photo` puts the reference picture's lettering, logo or wear onto a model that already
matches it. Optional, and only with the person's yes: `references/photo-projection.md`.

## Textures from Poly Haven (CC0, free)
`search_polyhaven(query, "textures")`, show a few choices, then
fetch it with `polyhaven.fetch` (change-asset skill, `references/blender-mcp.md` § Poly Haven). See `references/texturing.md`. Credit "Poly Haven
(polyhaven.com), CC0" in your answer and on the note.

## A model from Poly Haven
`search_polyhaven(query, "models")`, then
fetch it with `polyhaven.fetch` (change-asset skill, `references/blender-mcp.md` § Poly Haven), import its glTF, then export and import as any model.

## Several assets
`references/batch.md`.

## Hand-over
Report: version, size in metres, triangles, file sizes, what each file is for, licences and
credits, finishes and variations, check results with numbers, and what is still open.
