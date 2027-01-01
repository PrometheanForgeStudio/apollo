# AI generation

Adapted from blender-kiln. **AI generation is optional.** The default is a script you write. Offer
generation for organic or realistic forms, let the person choose, and never make a model download a
condition.

## Ways to start a generation

- `propose_run(asset_id, "prop-3d", {"source": "image", "image": "<file in the project>", ...})`:
  a picture to a model, on this machine. A person approves it before anything runs. Files named must
  be inside the project folder or the library (ask the person to put the picture there; a path
  relative to the project folder works).
- `propose_run(asset_id, "prop-3d-from-brief", {"brief": "...", ...})`: draws a concept image from
  the words (FLUX.2 Klein) and removes the background (BiRefNet). The person approves that concept;
  the back and right side are then drawn from it, and the person approves those before the model is
  built (`views=none` skips them). Pass `brief` in the parameters: the asset's brief is
  not taken on its own.
- Online generation on public Hugging Face Spaces (`hf-flux` concept image, `hf-trellis`
  image-to-3D) **uploads the picture or the words**. You cannot start it: `propose_run` never uses a
  remote service. The person picks it on the asset's New version form. Tell them that it uploads and
  under whose account it runs (the Hugging Face token saved in Apollo if there is one, else anonymous).
  Never read, print, copy or write a token.

Check first: `list_providers()` says what is installed and its licence; `plan_pipeline(name,
params)` says which provider would run each stage and whether this machine can.

### Useful parameters (both pipelines unless said)

| Parameter | Values |
|---|---|
| `provider.source` | `pixal3d` (default), `trellis-cpp`, `sf3d`, `hunyuan3d` (prop-3d only) |
| `picture_model` | `flux` (default), `qwen` (non-commercial, licence warning) |
| `target_height_m` | real height; the raw model is about 1 m tall |
| `max_triangles`, `cleanup` | `auto`, `rebuild`, `quads`, `decimate` |
| `seed` | another number gives another result |
| `image_licence` | what the person says about the picture's rights (prop-3d) |
| `back_view=draw`, `back_image`, `side_view=draw`, `right_image`, `left_image` | more views (prop-3d, Pixal3D) |
| `pixel_match` | `yes` copies the picture's own pixels onto the parts it sees |
| `lods`, `web_copy`, `texture_format` | lighter copies, compressed files |

**One view by default.** Use several views only when the person gives their own pictures of other
angles.

## Which backend

| Order | Id | Runs | Licence |
|---|---|---|---|
| 1 | `pixal3d` | this machine | code and weights usable; the bundled DINOv3 encoder asks "Built with DINOv3" and its licence |
| 2 | `trellis-cpp` (TRELLIS.2) | this machine; heavy | MIT weights; DINOv3 encoder as above |
| 3 | `hf-trellis` | online, the person's choice | MIT weights, but the Space bakes textures with NVIDIA's nvdiffrast (non-commercial): read it before shipping a model made this way |
| — | `sf3d` | this machine | off until the person agrees: free only under US$1M annual revenue |
| — | `hunyuan3d` | this machine | off until the person agrees. **Its licence does not apply in the European Union, the United Kingdom or South Korea**: do not use it, or ship anything made with it, there. Never propose it first; quote that line and wait for a yes |
| — | `meshy` | online, paid | **never**: rule, never spend |

A licence warning is approved by the person on the Models & tools page. Background removal is
BiRefNet (MIT); do not use RMBG-2.0 (CC BY-NC, non-commercial). Sending an already cut-out picture
(a transparent PNG) avoids any removal step.

## Concept images

Draw them with Apollo, not with an image tool of your own: those bill the person's account and
skip their approval.

Prompt: `<asset>, <style>, centered, isolated on a plain white background, three-quarter view,
single object`. Concept pictures have **no environment, ground or context**: transparent, or plain
white. For something that will be generated, ask for no ink outlines: a drawn concept's lines are
baked into the texture as black cracks and blots. A character to be rigged: ask for a T-pose,
arms out, in the prompt. Image models do not always obey "no ground" (grass and a drop shadow have
come back despite it): look at the cut-out before using it.

Draw with `prop-3d-from-brief`, or the person draws it on the asset's forms (FLUX.2 Klein locally,
FLUX.1-schnell on Hugging Face).

### When the free online quota is spent

Public Spaces share a daily GPU quota: about **2 minutes without a Hugging Face account, 3.5
minutes with a free one**, per call reserving the Space's declared time (60–120 s for a model, 90 s
for an image), and resetting **24 hours after the first call**, not at midnight. That is one or two
generations a day: say so before promising a batch. When it is spent, in order:

1. the person's own picture — a sketch, a photo, a screenshot;
2. a CC0 preview from Poly Haven of a similar model;
3. build by script from the brief, which needs no image;
4. wait for the reset, and say when.

Never suggest a paid plan to get the quota back.

## The result is a starting point, never a finished asset

Measured on TRELLIS.2 output:

- **always about 1 m tall**: set the real size;
- **far above any tier**, with open and non-manifold edges: clean and reduce;
- **one material**: glass and metal come out as one; split them and rebuild each;
- good proportions (better than one photo's, which perspective bends);
- concept ink lines baked into the texture: repaint or regenerate.

**Its best use is as a measuring template**: read proportions from the generated mesh, build a clean
model from the measures, take materials from the photo (`reference-fidelity.md`). If you finish it
directly:

- **thin parts are rebuilt, not decimated** — a simplifier breaks wires, bails and loops whatever the
  budget. Rebuild each as a curve with a round bevel: centre line from the dense mesh (slice along the
  part, one centroid per slice), radius from the slices. Decimate only the solid body;
- after reducing, `inspect_model` for open and non-manifold edges and look at a close-up of every thin
  part (`view_model(close=...)`) — a good silhouette score is not a pass.

## Repaint and repair a generated version

Through `propose_run(asset_id, "prop-3d", {...})`:

- a new skin on the same shape: `{"skin_version": "v0001", "skin": "make the roof red"}` (needs a
  version made from one or two pictures that kept its shape, and BiRefNet);
- fix marked spots: `{"fix_version": "v0001", "spots": "fill,x,y,z,size; smooth,..."}` with modes
  `fill`, `smooth`, `repaint`.

## A failed generation

Read `read_run_log(run_id)` and report the cause. A Space that is paused or erroring still answers
HTTP 200: give the person the Space's link and let them choose another source. Never switch source
silently, and never retry something that costs money.
