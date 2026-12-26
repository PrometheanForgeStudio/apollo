# Several assets in one batch

Adapted from blender-kiln's batch mode. Apollo cannot run unattended: **every script still needs
no approval**: what you send to Blender runs at once. Say so before you start.

## Ask once, at the start (one question at a time)
1. Theme or scene ("modern office, open space").
2. Visual style: realistic, stylised, low poly, cartoon.
3. Target: web GLB, Unity or Unreal FBX, AR, print, several.
4. Default detail tier: lightweight, balanced, detailed.
5. The asset list, one per line with a short description, and which have a reference picture (the
   person attaches each on the asset's page; you cannot).

## Shared palette
Propose it from the theme and references (`view_reference` to read materials), or take theirs, material by material, so the set looks
like one family:
```
wood:   light aged wood, warm    (polyhaven: wood_cabinet_worn_long)
metal:  brushed black, semi-matte (values: metallic 1.0, roughness 0.3)
fabric: dark grey heathered      (polyhaven: fabric_pattern_05)
plastic: matte black             (values: roughness 0.6, #2d2d2d)
```

## Method per asset
| The brief suggests | Method |
|---|---|
| Simple geometry (table, shelf, door, box, frame) | script |
| Organic or complex (ergonomic chair, lamp, plant, rock), characters | AI generation, proposed |
| Repetition (cables, grids, fences, railings) | script with arrays or geometry nodes (apply before export) |
| A very common object (keyboard, mouse, monitor, phone) | marketplace |

Tier per asset from the default unless obvious (a cable lightweight, a hero statue detailed).

## Recap, then let them edit
Show a table (number, asset, method, materials, tier, reference) and accept edits such as
"3 -> ai", "5 tier detailed", "2 materials wood + metal", "2 ref none", "remove 4". Estimate
honestly: blender-kiln measured about 30K model tokens per scripted asset, 20K marketplace, 60 to
80K AI, 40K geometry nodes, times 1.5 at the high end, ±50 %; your harness may differ.

Before starting, check what the list needs and say what is missing: `list_providers` for AI
generation, the Poly Pizza key for that source (Models & tools page).

## Run
`create_batch(title, items, target, tier, style, palette)` creates an asset for each item
(`{"name", "brief", "category", "method"}`; method `scripted`, `marketplace`, `ai` or
`geometry-nodes`; 1 to 50) and keeps the list; `target` is web, desktop or print. It builds nothing.
`get_batch(batch_id)` says where each stands and is what you resume from (without an id: every
batch). Then either:
- **One at a time**: build, import, look, review, finish, then the next.


For each asset:
- With a reference, read it first and add to the brief what it shows that the text does not (legs,
  drawer, handle shape, curvature). **The brief always wins**: "like this but without armrests"
  means no armrests. Log the enriched brief.
- Check the size in metres. Apply the shared palette by zone (texturing.md), guided by the picture.
- Marketplace: pick a result that fits the tier and licence (say which you take and its licence); none
  suitable means failed.
- Compare the final view with the reference and log a short verdict: proportions, structure, and
  close, partial or loose.
- `log_asset` its method, materials, results and errors.

States from `get_batch`: to do, queued, waiting for you, running, done, failed, interrupted (with the
error). "Done" means the version ran, not that you reviewed it. To redo one, change it in Blender and import it again. Rules while running:
- Never switch method on failure: skip it and report. Consistency beats completion.
- Do not stop the batch to ask; decisions come from the recap. If one cannot, mark it failed.
- Continue after errors. Fix an error on that asset and try once more, no more, then move on.
- Reductions past twice the tier's top are reported for review, not silently applied.
- Alert if one asset takes a disproportionate share of the triangle or size budget.
- Each asset keeps its own review rounds; a batch does not lower the bar (say what it costs and let them cap it).

## End report
```
Batch: office, 5/6 done, 1 failed
| # | Asset    | State   | Method      | Triangles | Size   | Note                          |
| 1 | desk     | done    | scripted    | 2.1K      | 340 KB |                               |
| 3 | keyboard | failed  | marketplace |           |        | nothing suitable on Sketchfab |
```
Give sizes and durations only if measured, never estimates. Offer: retry the failures, redo one
asset or all, edit the list (a new batch), or export and publish the finished ones.
