"""Cut-out picture -> textured GLB with Tencent's Hunyuan3D 2.1 (CUDA or ROCm). Runs in its own venv.

The shape model is unloaded before paint loads: together they do not fit a 24 GB card.
Settings are upstream's demo.py defaults; adapted from image-to-3dlab's hunyuan_cuda_generate.py
(Apache-2.0, commit 019edc4).
"""

from __future__ import annotations

import argparse
import gc
import os
import sys
from pathlib import Path


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("image", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--code", type=Path, required=True)
    ap.add_argument("--upscaler", type=Path, required=True)
    ap.add_argument("--seed", type=int, default=1234)
    a = ap.parse_args()
    sys.path[:0] = [str(a.code), str(a.code / "hy3dshape"), str(a.code / "hy3dpaint")]
    try:                       # upstream's shim for basicsr on a newer torchvision
        from torchvision_fix import apply_fix
        apply_fix()
    except ImportError:
        pass
    import torch
    from hy3dshape.pipelines import Hunyuan3DDiTFlowMatchingPipeline
    from PIL import Image
    from textureGenPipeline import Hunyuan3DPaintConfig, Hunyuan3DPaintPipeline

    if not torch.cuda.is_available():
        raise SystemExit("torch sees no GPU; check the driver")
    work = a.output.parent / "hunyuan"
    work.mkdir(parents=True, exist_ok=True)
    print("loading the shape model (1-3 minutes)", flush=True)
    shape = Hunyuan3DDiTFlowMatchingPipeline.from_pretrained("tencent/Hunyuan3D-2.1")
    mesh = shape(image=Image.open(a.image).convert("RGBA"), num_inference_steps=50, guidance_scale=5.0,
                 octree_resolution=384, generator=torch.manual_seed(a.seed))[0]
    mesh.export(str(work / "shape.glb"))
    del shape, mesh
    gc.collect()
    torch.cuda.empty_cache()
    print("loading the paint models", flush=True)
    config = Hunyuan3DPaintConfig(6, 512)
    paint_dir = a.code / "hy3dpaint"
    config.realesrgan_ckpt_path = str(a.upscaler)
    config.multiview_cfg_path = str(paint_dir / "cfgs" / "hunyuan-paint-pbr.yaml")
    config.custom_pipeline = str(paint_dir / "hunyuanpaintpbr")
    obj = work / "textured.obj"
    Hunyuan3DPaintPipeline(config)(mesh_path=str(work / "shape.glb"), image_path=str(a.image),
                                   output_mesh_path=str(obj))
    obj.with_suffix(".glb").replace(a.output)
    print(f"done: {a.output}", flush=True)
    sys.stdout.flush()
    os._exit(0)                # bpy and open3d can crash while Python shuts down, after the work is done


if __name__ == "__main__":
    main()
