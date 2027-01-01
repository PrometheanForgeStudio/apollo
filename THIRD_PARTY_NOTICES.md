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

## image-to-3dlab (AssetFurnace)

Parts of Apollo are adapted from image-to-3dlab, commit `019edc4`, under the Apache License,
Version 2.0 (the same text as Apollo's `LICENSE`):

- `packages/apollo/src/apollo_games/ai_scripts/roblox/roblox_export.py`: `roblox_export.py`, with
  `parse_glb` and `build_glb` from `glb_turn.py` (changes listed in the file).

The Apollo image also carries [hephaestus](https://github.com/PrometheanForgeStudio/hephaestus) and
[muse](https://github.com/PrometheanForgeStudio/muse), which list their own in their
`THIRD_PARTY_NOTICES.md`.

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
