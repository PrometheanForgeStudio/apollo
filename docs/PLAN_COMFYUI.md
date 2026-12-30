# Plan: Apollo's own node engine, working like ComfyUI

Status: 2026-12-30. Steps 1 to 6 (§7) are built, in part: step 4 without switch, batch and loop
nodes; steps 5 and 6 for Stable Diffusion 1.x only, without `UNETLoader`, `CLIPLoader`,
`DualCLIPLoader`, `VAELoader` and `KSamplerAdvanced`, and with no second architecture. The rest is a
proposal.

Owner's direction: Apollo gets its own engine, nodes and custom nodes, working as ComfyUI's do; a
node for each model Apollo already has; and one node that runs a ComfyUI workflow in ComfyUI. This
replaces the earlier idea of hosting ComfyUI's engine and editor.

Apollo does not load ComfyUI custom nodes or extensions. Those run only inside the ComfyUI node (§5).

## 1. Ground rule: our own code

ComfyUI is GPL-3.0 and Apollo is Apache-2.0. Write the engine and nodes from documented behaviour and
from permissively licensed libraries; copy nothing from ComfyUI or its frontend.

## 2. Engine

Today every node is its own process and hands on files. A sampler needs a loaded model, text
encodings and latents passed in memory.

- **Core** (stdlib, as now): the graph, type checks, run order, cache keys, gates, versions, licences.
- **Worker** (its own Python environment): runs in-memory nodes and keeps their values. It starts for
  a run and ends with it; keeping it warm between runs comes later.
- **Process nodes** (Blender, engines, today's tools): unchanged.

Behaviour to match: typed ports (`MODEL`, `CLIP`, `VAE`, `CONDITIONING`, `LATENT`, `IMAGE`, `MASK`,
…), only what feeds an output runs, a node runs again only when its inputs changed, a queue, lists
and batches, lazy inputs. Node expansion (loops) comes last.

In-memory values are never saved. A gate can sit only after a node with a file output; after it, a new
worker recomputes what it needs, with the same seeds.

`apollo.workflow/1` is extended with the new port types, subgraphs, bypass and mute. Old files still
open.

## 3. Nodes

### Models Apollo already has

Apollo has 79 node types. A model is chosen with a node's provider list, so most are covered already.
Capabilities with no node (registry checked 2026-12-29):

| Provider | Capability |
|---|---|
| `pagan` | image from text |
| `segan` | audio from text |
| `2d` | pack an atlas, check 2D |
| `godot-import`, `unreal-import`, `unity-import` | engine import check; `engine.export` already runs these |

Add nodes for the first three rows. Models that only work as a whole (mflux, Pixal3D, ACE-Step, …)
stay one node each.

### ComfyUI-style nodes, built by us

The owner wants ComfyUI's basic nodes, so that Apollo has the same types of node. Each has the same
class name, inputs, outputs, settings and defaults (§8), with Apollo's own code behind it.

ComfyUI's core set is large. Build the basic ones first, then by family as workflows need them.

| Family | Examples |
|---|---|
| Image and mask | load, save, preview, resize, crop, composite, invert |
| Utility | primitives, text join, math, switch, batch |
| Loading | checkpoint, diffusion model, VAE, text encoder, LoRA |
| Sampling | text encode, empty latent, sampler, decode, encode |
| Control | ControlNet, inpaint, upscale |
| Video, audio, 3D | after the above |

For loading and sampling, use `diffusers` in the worker: its documentation shows text encoding split
from denoising and decoding, and single-file checkpoint loading. Check its licence and each model
family on this Mac before relying on it. Every architecture is separate work: start with one.

The same settings and seed will not give the same picture as ComfyUI.

## 4. Custom nodes

Apollo's own API, shaped like ComfyUI's so it is familiar:

```python
class Invert(apollo.Node):
    INPUT_TYPES = {"required": {"image": ("IMAGE",)}}
    RETURN_TYPES = ("IMAGE",)
    CATEGORY = "image"

    def run(self, image):
        return (1.0 - image,)
```

- A pack is a folder in the project's `apollo/nodes/` or the user's data folder: code plus a manifest
  of nodes, needed packages and licences. The manifest is static, so listing nodes runs no code.
- It runs in the worker or a process of its own, never in the core. Its hash is part of the cache key.
- A custom node runs with the person's rights. A person approves a pack before its first run and
  after every change. Agents cannot install or approve one.
- Not sandboxed on Linux or Windows.

## 5. The ComfyUI node

One node, `comfy.run`, for whatever only ComfyUI can do, its custom nodes included.

- Takes a workflow, and names which of its settings are the node's inputs and outputs.
- Sends it to a ComfyUI the person installed and started, on `127.0.0.1`; fetches the results as
  files.
- Starts with ComfyUI's API-format export. The UI format needs a converter: later.
- The person approves a workflow before its first run. A model with no licence record is `unknown`.
- JavaScript extensions are used in ComfyUI itself, when making the workflow.

It replaces the `comfyui` provider, which from reading the code likely cannot work: it sends POST to
the GET route `/system_stats`, fetches images from the wrong address, its custom node allow-list
compares node class names with a pack name, and it records ComfyUI as MIT (it is GPL-3.0).

## 6. Editor

Extend the React Flow editor: settings on the node, previews, groups, reroute, bypass and mute,
subgraphs, queue, seed control, search to add, drag a workflow or picture in.

## 7. Steps

| # | Step | Done when | Downloads |
|---|---|---|---|
| 1 | Worker, in-memory values, custom node API, with small stdlib test nodes | A custom pack appears, is approved, runs and is cached | none |
| 2 | Missing model nodes; editor behaviour | Today's workflows still run | none |
| 2b | Game nodes that need no model (§9) | Sprite, tile and texture graphs use them | image libraries |
| 3 | `comfy.run` | A real ComfyUI workflow makes a version | ComfyUI, a model |
| 4 | Image, mask and utility nodes | A graph edits a picture without a model | image libraries |
| 5 | Loading and sampling nodes, one architecture | Text to picture, node by node, on this Mac | PyTorch, diffusers, a model |
| 6 | LoRA, ControlNet, inpaint, upscale; more architectures | Each proven with a real run | per model |

Every download is listed with size and licence and asked for first. New dependencies appear on the
Models & tools page, Downloads tab.

## 8. Basic nodes to match

Read 2026-12-29 from ComfyUI's `master`:
[nodes.py](https://github.com/Comfy-Org/ComfyUI/blob/master/nodes.py) and
[nodes_upscale_model.py](https://github.com/Comfy-Org/ComfyUI/blob/master/comfy_extras/nodes_upscale_model.py).
**Check** marks rows that came from a summary of the file, or were not read at all: compare them with
`/object_info` of a real ComfyUI before building. `?` marks an optional input.

| Node | Inputs and settings | Outputs | Step | Check |
|---|---|---|---|---|
| `LoadImage` | image | IMAGE, MASK | 4 | yes |
| `LoadImageMask` | image, channel | MASK | 4 | yes |
| `SaveImage` | images, filename_prefix | none | 4 | yes |
| `PreviewImage` | images | none | 4 | yes |
| `ImageScale` | image, upscale_method, width, height, crop | IMAGE | 4 | yes |
| `ImageScaleBy` | image, upscale_method, scale_by | IMAGE | 4 | yes |
| `ImageInvert` | image | IMAGE | 4 | yes |
| `ImageBatch` (deprecated there) | image1, image2 | IMAGE | 4 | yes |
| `ImagePadForOutpaint` | image, left, top, right, bottom, feathering | IMAGE, MASK | 4 | yes |
| `PrimitiveNode`, `Reroute`, `Note` | editor nodes | | 2 | not read |
| `CheckpointLoaderSimple` | ckpt_name | MODEL, CLIP, VAE | 5 | |
| `UNETLoader` | unet_name, weight_dtype | MODEL | 5 | yes |
| `CLIPLoader` | clip_name, type, device? | CLIP | 5 | yes |
| `DualCLIPLoader` | clip_name1, clip_name2, type, device? | CLIP | 5 | yes |
| `VAELoader` | vae_name | VAE | 5 | |
| `CLIPTextEncode` | text, clip | CONDITIONING | 5 | |
| `CLIPSetLastLayer` | clip, stop_at_clip_layer (-1) | CLIP | 5 | |
| `EmptyLatentImage` | width (1024), height (1024), batch_size (1) | LATENT | 5 | yes |
| `KSampler` | model, seed, steps (20), cfg (8.0), sampler_name, scheduler, positive, negative, latent_image, denoise (1.0) | LATENT | 5 | yes |
| `KSamplerAdvanced` | model, add_noise, noise_seed, steps, cfg, sampler_name, scheduler, positive, negative, latent_image, start_at_step, end_at_step, return_with_leftover_noise | LATENT | 5 | yes |
| `VAEDecode` | samples, vae | IMAGE | 5 | |
| `VAEEncode` | pixels, vae | LATENT | 5 | |
| `ConditioningCombine` | conditioning_1, conditioning_2 | CONDITIONING | 5 | |
| `ConditioningZeroOut` | conditioning | CONDITIONING | 5 | |
| `ConditioningSetArea` | conditioning, width, height, x, y, strength | CONDITIONING | 6 | |
| `VAEEncodeForInpaint` | pixels, vae, mask, grow_mask_by (6) | LATENT | 6 | |
| `SetLatentNoiseMask` | samples, mask | LATENT | 6 | yes |
| `LatentUpscale` | samples, upscale_method, width, height, crop | LATENT | 6 | yes |
| `LatentUpscaleBy` | samples, upscale_method, scale_by (1.5) | LATENT | 6 | yes |
| `LoraLoader` | model, clip, lora_name, strength_model, strength_clip | MODEL, CLIP | 6 | |
| `LoraLoaderModelOnly` | model, lora_name, strength_model | MODEL | 6 | |
| `ControlNetLoader` | control_net_name | CONTROL_NET | 6 | |
| `ControlNetApplyAdvanced` | positive, negative, control_net, image, strength, start_percent, end_percent, vae? | CONDITIONING, CONDITIONING | 6 | |
| `UpscaleModelLoader` | model_name | UPSCALE_MODEL | 6 | type name |
| `ImageUpscaleWithModel` | upscale_model, image | IMAGE | 6 | |

## 9. Game and asset nodes

The owner wants much more for games than the basic nodes. Researched 2026-12-29 (GitHub and Hugging
Face; nothing installed or run; a licence screen, not legal advice). Check each licence again before
using its code or weights.

How each is brought in: **port** = the pack's code is MIT or Apache, so it may be reused with its
notice; **write** = its code is GPL or unlicensed, so Apollo writes its own from what it does.

| Order | Nodes | Seen in | How |
|---|---|---|---|
| 1 | Math, switch, list, string, loop, image and mask ops | rgthree, essentials (MIT); KJNodes (GPL) | port, write |
| 2 | Crop-and-stitch inpaint, outpaint, seamless tiling | GPL packs | write |
| 3 | Palettes, grid detection, outline-keeping pixelize, chroma key | PixelOE, thalismind (Apache); pixeldetector (MIT) | port |
| 4 | Rotations, animation sheets, autotiles, rig parts, palette swap | spritekiln (GPL), H3Anim and SpriteSheetMaker (Apache) | write, port |
| 5 | Pose, depth, normal and line maps | controlnet_aux, Depth Anything 3, StableNormal (Apache) | port; audit each model |
| 6 | Multi-view turnarounds and camera angles | MV-Adapter (Apache), qwenmultiangle (MIT) | port |
| 7 | Upscale | SeedVR2 (Apache) | port |
| 8 | Masks from a text prompt | SAM 3 (SAM licence, gated) | read its terms first |
| 9 | Voices and speech | Chatterbox (MIT), Qwen3-TTS, Kokoro (Apache) | port |
| 10 | Text to motion; video to sprites | Kimodo (Apache, needs a GPU), Wan 2.2 (Apache) | port |
| 11 | UV unwrap, retopology, part splitting | xatlas (MIT); LATO2 and GeometryPack (GPL, CUDA) | port, write |

**Do not use** for this game: Hunyuan models (the licence excludes the EU; Apollo already warns),
MMAudio weights (non-commercial), Ubisoft CHORD (research only), MatAnyone and PartField
(non-commercial), InsightFace-based identity nodes, DepthCrafter (academic).

**Check:** whether Apollo's TRELLIS path uses `nvdiffrast`, which is for research only; the research
found TRELLIS.2 setups pulling it in.

## 10. A video app later

The owner plans a separate app for making video, mainly for YouTube, built on Apollo.

- `tools/core/nodes/` imports nothing of games, engines or assets, and a test keeps it so.
- `VIDEO` is already a file type beside `IMAGE` and `AUDIO`.
- Still tied to the game studio: the graph compiler (`tools/core/workflow/`), the asset library and the web
  app. When the video app starts, move the engine, the runner and the editor into shared packages and
  leave the node sets to each app.
