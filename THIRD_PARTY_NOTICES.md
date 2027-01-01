# Third-party notices

## shadcn/ui components

`packages/ui/src/components/` holds components copied from shadcn/ui (MIT), some changed:

```
MIT License

Copyright (c) 2023 shadcn

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## Real-ESRGAN network

`packages/muse/src/muse/models/realesrgan/upscale.py` defines the Real-ESRGAN x4plus network
(https://github.com/xinntao/Real-ESRGAN):

```
BSD 3-Clause License

Copyright (c) 2021, Xintao Wang
All rights reserved.

Redistribution and use in source and binary forms, with or without
modification, are permitted provided that the following conditions are met:

1. Redistributions of source code must retain the above copyright notice, this
   list of conditions and the following disclaimer.

2. Redistributions in binary form must reproduce the above copyright notice,
   this list of conditions and the following disclaimer in the documentation
   and/or other materials provided with the distribution.

3. Neither the name of the copyright holder nor the names of its
   contributors may be used to endorse or promote products derived from
   this software without specific prior written permission.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE
FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL
DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR
SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER
CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY,
OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
```

## image-to-3dlab (AssetFurnace)

Parts of Apollo are adapted from image-to-3dlab, commit `019edc4`, under the Apache License,
Version 2.0 (the same text as Apollo's `LICENSE`):

- `packages/muse/src/muse/models/pixal3d/install.py`: the step-count patch for pixal3d.cpp.
- `packages/muse/src/muse/models/pixal3d/provider.py`: the guidance value, step default and front turn.
- `packages/muse/src/muse/blender_scripts/split_props.py`: grouping loose parts into props, and their order.
- `packages/muse/src/muse/blender_scripts/upright.py`: `square_up`.
- `packages/muse/src/muse/models/pixel_match/`: `photo_paint.py`, `view_align.py` and
  `side_paint.py` (imports changed).
- `packages/muse/src/muse/models/views.py` and `packages/muse/src/muse/models/flux/back_view_provider.py`: view framing,
  cameras, grey backdrop and back-view wording.
- `packages/muse/src/muse/models/spot_fix/spot_fix.py`: `spot_fix.py`, with `weld` and
  `vertex_normals` from `surface_calm.py` (changes listed in the file).
- `packages/muse/src/muse/models/pixal3d/shape_patch.py`: the shape save and reuse patch for pixal3d.cpp.
- Skins (`skin_stages` in `pipelines/builtin/skins.py`, the skin prompt in `models/flux/back_view_provider.py`, the framing
  check in `models/views.py`): the flow, wording and tolerance of `viewer/skins_api.py`.
- `packages/muse/src/muse/models/realesrgan/`: `hero.py` (unchanged but for a note) and
  `upscale.py` (the Real-ESRGAN network, BSD-3-Clause weights not shipped); `run.py` follows
  `scripts/hero_route.py`.
- `packages/muse/src/muse/models/hunyuan/shape.py` and `packages/muse/src/muse/models/hunyuan/provider.py`: the settings
  and two-step run of `scripts/hunyuan_mlx_xiong_generate.py`. The port itself (`hunyuan_mlx/`, MIT)
  is not in this repository; `models/hunyuan/install.py` fetches it at that commit.
- `packages/apollo/src/apollo_games/ai_scripts/roblox/roblox_export.py`: `roblox_export.py`, with
  `parse_glb` and `build_glb` from `glb_turn.py` (changes listed in the file).
- `packages/muse/src/muse/models/gltfpack/install.py`: the release pins of `scripts/bootstrap_gltfpack.py`.
- `packages/muse/src/muse/models/flux/install.py` and `packages/muse/src/muse/models/flux/klein.py`: the release and weight pins, and the
  `sd-cli` arguments, of `bootstrap_qwen_image.py`, `bootstrap_flux_image.py` and `viewer/image_api.py`.
- `packages/muse/src/muse/models/sf3d/install.py`, `generate.py` and `provider.py` beside it:
  `patch_sf3d_mps_queue.py`, `bootstrap_sf3d.py` and `sf3d_backend.py`.
- `packages/muse/src/muse/blender_helpers/`: the Blender helper scripts and the modules they import,
  unchanged, with its LICENSE and NOTICE beside them.
- The engine (https://github.com/PrometheanForgeStudio/hephaestus), which the Apollo image carries:
  `hephaestus/lib/addon_manifest.py`: `addons.py` (list-label wording changed);
  `hephaestus/addons.py`: adapted from `addon_install.py`; `hephaestus/gpu.py`: from `host.py`.
- `packages/muse/src/muse/models/hunyuan/install_linux.py`, `models/hunyuan/cuda.txt` and
  `models/hunyuan/generate_official.py`: `bootstrap_hunyuan_cuda.py`, `bootstrap_hunyuan_rocm.py`,
  `patch_hunyuan_rocm.py`, `hunyuan_cuda_generate.py`, `host.py`; `models/sf3d/install.py` also
  `patch_sf3d_linux.py` and `bootstrap_sf3d_rocm.py`.
- `packages/muse/src/muse/models/qwen_image/provider.py`: the settings of `viewer/image_api.py`.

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

## shadcn/ui skills

`.agents/skills/shadcn/` and `.agents/skills/migrate-radix-to-base/` are copied from
[shadcn-ui/ui](https://github.com/shadcn-ui/ui), commit `7d685c2`, under the MIT License:

```
MIT License

Copyright (c) 2023 shadcn

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## find-skills skill

`.agents/skills/find-skills/` is copied from
[vercel-labs/skills](https://github.com/vercel-labs/skills), commit `cf40f6e`, under the MIT License:

```
MIT License

Copyright (c) 2026 Vercel, Inc.

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
