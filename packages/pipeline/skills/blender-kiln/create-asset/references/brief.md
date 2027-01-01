# The brief

Adapted from blender-kiln. Only the **type** of thing and a **description** are mandatory; infer
the rest from the request and the project, and state your assumptions.

## Parameters

| Parameter | Default | Notes |
|---|---|---|
| Type (prop, environment, character, vehicle...) | ask | decides the asset's `category` |
| Brief (description, context, mood) | ask | goes in `create_asset(brief=...)`; feeds searches and prompts |
| Engine | the project's | godot, unreal, unity, generic |
| Export target | glb | glb, fbx, usdz, stl, 3mf (finish-asset skill) |
| Print | none | when the brief says it will be 3D printed: FDM or resin, height in mm, colours the printer has (with one colour, which regions are painted and which become separate parts). Then read `print-modelling.md` before the first primitive |
| Detail tier | balanced | lightweight / balanced / detailed / a number. Soft ranges, never caps (`topology.md`) |
| Style | realistic | realistic, stylised, cartoon, low poly: decides the method and the materials |
| Way of working | on your own | or step by step, when the person wants to confirm each stage |

## Confirming

With a reference image, look at it (`view_reference`) and add the visible details the brief does not
mention (number of legs, curvature, handle shape, proportions).

**The person's brief always wins over the image.** "Like this but without armrests" means no
armrests: never bring a contradicted detail back from the picture. The picture is a starting point;
the brief is the last word.

Say the brief back in one or two lines and ask:

> OK: medieval wooden chair, stylised, for web (glb), balanced tier (1.5–5K triangles). From your
> picture I also see a curved backrest, four turned legs and cross braces. Good?

One photo cannot say everything. In the same message settle:

- the **real size** (ask; otherwise state the usual size as an assumption);
- the **camera's elevation**, read on a visible rim (`reference-fidelity.md`);
- for an asset whose back, sides or underside will be seen, **ask for side and top views**.

When the person asked you to work without stopping, do not wait: write the assumptions into the log
(`log_asset`) and in your final answer.

Each extra round costs the person time. Settle the questions before
the first script, not after it.
