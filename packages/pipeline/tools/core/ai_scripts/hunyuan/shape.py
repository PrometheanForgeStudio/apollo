"""Cut-out picture -> untextured mesh (OBJ) with Hunyuan3D 2.0. Run with the port's shape environment.

Settings are image-to-3dlab's (`scripts/hunyuan_mlx_xiong_generate.py`): 30 steps, guidance 5,
8-bit weights, octree 512, then decimation.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("image", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--code", type=Path, required=True, help="the port's shape folder")
    ap.add_argument("--weights", type=Path, required=True)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--faces", type=int, default=300_000)
    args = ap.parse_args()
    sys.path.insert(0, str(args.code))

    import fast_simplification
    import mlx.core as mx
    import trimesh
    from hy3dmlx.pipeline import Hunyuan3DShapePipeline

    pipe = Hunyuan3DShapePipeline.from_pretrained(str(args.weights), dtype=mx.float16, quantize=8)
    mesh = pipe.generate(str(args.image), num_inference_steps=30, guidance_scale=5.0, octree_resolution=512,
                         seed=args.seed, octree_decode=True, compile_dit=True)
    print(f"shape: {len(mesh.faces):,} faces", flush=True)
    if len(mesh.faces) > args.faces:
        vertices, faces = fast_simplification.simplify(mesh.vertices, mesh.faces, target_count=args.faces)
        mesh = trimesh.Trimesh(vertices=vertices, faces=faces, process=False)
        print(f"decimated to {len(mesh.faces):,} faces", flush=True)
    mesh.export(str(args.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
