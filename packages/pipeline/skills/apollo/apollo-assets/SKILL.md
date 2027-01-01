---
name: apollo-assets
description: Make, change, check, finish and animate a 3D model in Apollo - saving results as new versions, building with Blender scripts, and the rules Apollo keeps. Read before any work on an asset, together with the kiln skill when it is installed.
---

# Assets in Apollo

If the `kiln` skill is installed (Settings, Catalog), follow its method for modelling, texturing,
review and animation. **Where it differs from this page, this page wins.** Without Kiln, work from
this page.

## Rules

1. **A change is a new version.** Never overwrite a model or a file a person has. Save results with
   `import_project_model` (with `asset_id` for an existing asset), from `<project>/apollo/incoming/`.
2. **You cannot approve anything.** A person approves in the web app. Never say or imply you can.
3. **Never spend money,** and never remove a watermark or attribution.
4. **One asset at a time,** only the one asked for.
5. **Never destroy silently:** say what deleting or decimating loses, and wait for the answer.
6. **Look after every change** that touched geometry or materials, from two opposite sides:
   `view_model`, then `inspect_model`. Numbers never replace a look.
7. **Record the licence** of everything downloaded or generated.
8. 1 unit is 1 metre, Z up, front -Y, origin at the centre of the base.
9. A missing tool or model: check `list_providers()`, then send the person to Models & tools.
   Never install anything yourself.
10. Answer in the language the request was written in.

## A new model

1. `list_assets()`, and `read_asset_log(asset_id)` if it exists. `list_project_models()`: offer to
   import a file that is already there.
2. Settle the brief: what, size, style, engine, triangle budget. Say what you assumed.
3. `create_asset` if it does not exist. Write the parts, palette and materials with `log_asset`.
4. Build in steps with `run_build_script`, the first with `start="new"`. Read
   [references/blender.md](references/blender.md) first.
5. `import_project_model`, wait for the run (`list_runs`, `read_run_log`), `inspect_model`,
   `view_model(asset_id, version)`. If their asset page is open, `open_model`.
6. `log_asset`: what was built, the counts, what is open.

A tileset or a surface material is not modelled: propose its pipeline with `propose_run`.
Characters, rigs and motions: `list_providers()` says which riggers and motion tools are ready.

## Notes on a model

`list_notes`, look at each spot with `view_note`, change it as a new version, then say what was
done. A person closes a note.

## Report

Size, triangles against the budget, what you looked at and what you did not, check results,
licences, what is open.
