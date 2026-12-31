# Plan: what is pending

State on 2026-12-31. Nothing here is started unless it says so.

## 1. To build or fix

| What | State | Done when |
| --- | --- | --- |
| Extending a video | `video.extend` runs, but the new frames smear; the cause is not known | the added frames look like the rest of the clip |
| LoRAs and guidance controls for other model families | Stable Diffusion 1.5 only; needs model downloads, so ask first | each runs on the family picture models default to |
| Plugin inside Godot | none; Apollo exports into a Godot project today | the project's assets are listed and imported from inside the editor |
| Plugins inside Unity and Unreal | none; neither can be tried here without installing it | as for Godot |
| A list into more than one input of a node | one input is run over; the others take one item | decide whether pairs or all combinations are wanted |
| Labs for your own workflows | only the guided templates are listed | a saved workflow can be offered as a one-task screen |

## 2. Never run, or run once

- The `guided-smooth` template, and `video.generate` at its default size (its time is an estimate).
- `image.refine-face`.
- Video tracking, camera orbit, the surface maps and the video model nodes each ran once or a few
  times on one Mac (M1 Pro, 16 GB). No other machine or system was tried.

## 3. Weak with the local models

- Video is slow: minutes for a short, small clip.
- Extending a picture and drawn walk cycles give rough results.
- Unseen sides, materials, hands and faces.
- The normal map in `guided-surface-maps` is worked out from the paint, so dark lines read as
  grooves. A model that estimates normals would be better.

## 4. To decide

- Which further video nodes and project input and output nodes are wanted. They have not been
  listed yet.
- Team controls such as per-member limits. Spending and credits are out of scope.
