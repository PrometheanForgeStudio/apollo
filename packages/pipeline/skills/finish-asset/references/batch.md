# Several assets in one batch

Adapted from blender-kiln's batch mode. Apollo cannot run unattended: **every script still needs
the person's approval**, one by one. A batch saves deciding, not approving. Never ask to skip it.

## Ask once, at the start (one question at a time)
1. Theme or scene ("modern office, open space").
2. Visual style: realistic, stylised, low poly, cartoon.
3. Target: web GLB, Unity or Unreal FBX, AR, print, several.
4. Default detail tier: lightweight, balanced, detailed.
5. The asset list, one per line with a short description, and which have a reference picture (the
   person attaches each on the asset's page; you cannot).

## Shared palette
Propose it from the theme and references, or take theirs, material by material, so the set looks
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
"3 -> ai", "5 tier detailed", "remove 4". Estimate honestly: blender-kiln measured about 30K model
tokens per scripted asset, 20K marketplace, 60 to 80K AI, times 1.5 at the high end, ±50 %; your
harness may differ.

## Run
Create each with `create_asset` (brief = its line plus the shared style and palette), and log the
whole manifest with `log_asset` on the first one: it is what you resume from. Then either:
- **One at a time** (default): build, approve, look, review, finish, then the next.
- **Queue all** if the person prefers to approve in a row: submit every `create_model` first
  (scripts share the same helper functions and material values), then look as each runs. Say that
  each still waits for their click and that nothing is reviewed until you have looked.

Status per asset: pending, waiting for approval (`show_asset` approvals), done, failed (with
`last_error` or `read_script_log`). Rules while running:
- Never switch method on failure: skip it and report. Consistency beats completion.
- Do not stop the batch to ask; decisions come from the recap. If one cannot, mark it failed.
- Continue after errors. Fix a script error on that asset and resubmit once, no more, then move on.
- Reductions past twice the tier's top are reported for review, not silently applied.
- Alert if one asset takes a disproportionate share of the triangle or size budget.
- Each asset keeps its own review rounds; a batch does not lower the bar (tell them the cost in
  approvals and let them cap it).

## End report
```
Batch: office, 5/6 done, 1 failed
| # | Asset    | State   | Method     | Triangles | Note                           |
| 1 | desk     | done    | script     | 2.1K      |                                |
| 3 | keyboard | failed  | market     |           | nothing suitable on Sketchfab  |
```
Offer: retry the failures, redo one asset, or export and publish the finished ones.
