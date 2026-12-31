"""Run Direct3D-V3 in its own environment: a cut-out picture and a coarse GLB in, a finer GLB out.

Uses upstream's Python API, not its `infer.py`, which would fetch BiRefNet for a background the
picture does not have and reach for VecShape and Qwen-Image.
"""

from __future__ import annotations

import argparse
import sys


def fit_like(mesh, coarse) -> None:
    """The model works in a unit box of its own: give the result the coarse mesh's size and place."""
    low, high = mesh.bounds
    target_low, target_high = coarse.bounds
    mesh.apply_translation(-(low + high) / 2)
    mesh.apply_scale((target_high - target_low).max() / (high - low).max())
    mesh.apply_translation((target_low + target_high) / 2)


def main() -> None:
    ap = argparse.ArgumentParser()
    for name in ("image", "mesh", "out"):
        ap.add_argument(name)
    for name in ("--code", "--model", "--encoder"):
        ap.add_argument(name, required=True)
    ap.add_argument("--resolution", type=int, default=1024)
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--target-faces", type=int, required=True)
    ap.add_argument("--texture", help="the colour picture to paint from; without it, geometry only")
    args = ap.parse_args()

    sys.path.insert(0, args.code)
    from PIL import Image
    from direct3d.pipeline import RESOLUTIONS, Direct3DV3Pipeline
    from direct3d.utils.mesh import load_coarse

    class Pipeline(Direct3DV3Pipeline):
        def _read_config(self, filename):
            config = super()._read_config(filename)
            if args.texture:
                return config
            # Upstream loads the albedo model whenever the index names one.
            return {k: v for k, v in config.items() if not k.startswith("texture_")}

    print("loading the model", flush=True)
    pipeline = Pipeline(args.model, stages=tuple(r for r in RESOLUTIONS if r <= args.resolution),
                        image_encoder=args.encoder, torch_dtype=None, revision=None,
                        local_files_only=True).to("cuda")
    coarse = load_coarse(args.mesh)
    done_stages = [r for r in RESOLUTIONS if r <= args.resolution]

    def step(stage, done, total):
        fraction = (done_stages.index(stage) + done / total) / (len(done_stages) + bool(args.texture))
        print(f"apollo-progress {fraction:.3f} {stage}: step {done} of {total}", flush=True)

    colour = Image.open(args.texture).convert("RGBA") if args.texture else None
    mesh = pipeline(Image.open(args.image).convert("RGBA"), coarse, resolution=args.resolution, seed=args.seed,
                    target_faces=args.target_faces, background_removed=True, generate_texture=bool(args.texture),
                    texture_image=colour, on_sampling_step=step)
    fit_like(mesh, coarse)
    mesh.export(args.out)


if __name__ == "__main__":
    main()
