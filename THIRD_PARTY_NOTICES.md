# Third-party notices

## image-to-3dlab (AssetFurnace)

Parts of Apollo are adapted from image-to-3dlab, commit `019edc4`, under the Apache License,
Version 2.0 (the same text as Apollo's `LICENSE`):

- `packages/pipeline/tools/core/pixal3d_setup.py`: the step-count patch for pixal3d.cpp.
- `packages/pipeline/tools/core/providers/pixal3d.py`: the guidance value, step default and front turn.
- `packages/pipeline/tools/core/blender_scripts/split_props.py`: grouping loose parts into props, and their order.
- `packages/pipeline/tools/core/blender_scripts/upright.py`: `square_up`.
- `packages/pipeline/tools/core/ai_scripts/pixel_match/`: `photo_paint.py`, `view_align.py` and
  `side_paint.py` (imports changed).
- `packages/pipeline/tools/core/ai_scripts/views.py` and `providers/back_view.py`: view framing,
  cameras, grey backdrop and back-view wording.
- `packages/pipeline/tools/core/ai_scripts/spot_fix/spot_fix.py`: `spot_fix.py`, with `weld` and
  `vertex_normals` from `surface_calm.py` (changes listed in the file).
- `packages/pipeline/tools/core/pixal3d_shape_patch.py`: the shape save and reuse patch for pixal3d.cpp.
- Skins (`_skin_stages` in `pipelines.py`, the skin prompt in `providers/back_view.py`, the framing
  check in `ai_scripts/views.py`): the flow, wording and tolerance of `viewer/skins_api.py`.
- `packages/pipeline/tools/core/ai_scripts/hero/`: `hero.py` (unchanged but for a note) and
  `upscale.py` (the Real-ESRGAN network, BSD-3-Clause weights not shipped); `run.py` follows
  `scripts/hero_route.py`.
- `packages/pipeline/tools/core/ai_scripts/hunyuan/shape.py` and `providers/hunyuan.py`: the settings
  and two-step run of `scripts/hunyuan_mlx_xiong_generate.py`. The port itself (`hunyuan_mlx/`, MIT)
  is not in this repository; `hunyuan_setup.py` fetches it at that commit.
- `packages/pipeline/tools/core/ai_scripts/roblox/roblox_export.py`: `roblox_export.py`, with
  `parse_glb` and `build_glb` from `glb_turn.py` (changes listed in the file).
- `packages/pipeline/tools/core/gltfpack_setup.py`: the release pins of `scripts/bootstrap_gltfpack.py`.
- `packages/pipeline/tools/core/sdcpp_setup.py` and `klein.py`: the release and weight pins, and the
  `sd-cli` arguments, of `bootstrap_qwen_image.py`, `bootstrap_flux_image.py` and `viewer/image_api.py`.
- `packages/pipeline/tools/core/sf3d_setup.py`, `ai_scripts/sf3d/generate.py` and `providers/sf3d.py`:
  `patch_sf3d_mps_queue.py`, `bootstrap_sf3d.py` and `sf3d_backend.py`.
- `packages/pipeline/tools/blender_helpers/`: the Blender helper scripts and the modules they import,
  unchanged, with its LICENSE and NOTICE beside them.
- `packages/pipeline/tools/lib/addon_manifest.py`: `addons.py` (list-label wording changed);
  `core/addons.py`: adapted from `addon_install.py`.
- `packages/pipeline/tools/core/hunyuan_linux_setup.py`, `gpu.py`, `locks/hunyuan-cuda.txt` and
  `ai_scripts/hunyuan/generate_official.py`: `bootstrap_hunyuan_cuda.py`, `bootstrap_hunyuan_rocm.py`,
  `patch_hunyuan_rocm.py`, `hunyuan_cuda_generate.py`, `host.py`; `sf3d_setup.py` also
  `patch_sf3d_linux.py` and `bootstrap_sf3d_rocm.py`.
- `packages/pipeline/tools/core/providers/qwen_image.py`: the settings of `viewer/image_api.py`.

Its NOTICE file:

```
image-to-3dlab
Copyright 2026 Bingeljell and image-to-3dlab contributors
https://github.com/Bingeljell/image-to-3dlab

Licensed under the Apache License, Version 2.0 (see LICENSE).

If you fork this project, or build on it and share the result, please keep this
NOTICE file and credit image-to-3dlab with a link to the repository above.
Section 4(d) of the licence asks the same of every redistribution.

Third-party code and models
---------------------------
This project builds on other people's work, each under its own licence:

- hunyuan_mlx/ is ZimengXiong/Hunyuan3D-MLX, MIT (see hunyuan_mlx/LICENSE).
- image_to_3dlab/motions/ holds animation clips made with NVIDIA Kimodo. Kimodo is
  licensed by NVIDIA Corporation under the NVIDIA Open Model License; NVIDIA claims
  no ownership of its outputs.
- The auto-rig uses VAST-AI SkinTokens (MIT), cloned at setup, not shipped here.
- Model weights are never shipped here. Each backend's weights keep their own
  licence (Tencent Hunyuan Community, Stability AI Community, DINOv3, Qwen
  Research and others), and those terms apply no matter what this licence says.

Full credits: docs/info_and_credits.md
```
