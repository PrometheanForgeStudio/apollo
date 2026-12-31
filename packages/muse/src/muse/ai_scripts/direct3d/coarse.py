"""VecShape in Direct3D-V3's environment: a cut-out picture in, a coarse GLB out."""

from __future__ import annotations

import argparse


def main() -> None:
    ap = argparse.ArgumentParser()
    for name in ("image", "out"):
        ap.add_argument(name)
    for name in ("--model", "--encoder"):
        ap.add_argument(name, required=True)
    ap.add_argument("--seed", type=int, default=2026)
    args = ap.parse_args()

    import trimesh
    from PIL import Image
    from vecshape import VecShapePipeline

    class Pipeline(VecShapePipeline):
        def _read_config(self, filename):
            config = super()._read_config(filename)
            if "conditioning" in config:      # the index names the encoder on the Hub: use the copy on disk
                config["conditioning"] = {**config["conditioning"], "model": args.encoder}
            return config

    pipeline = Pipeline.from_pretrained(args.model, local_files_only=True).to("cuda")
    # With transparency it never loads its background remover.
    mesh = pipeline(Image.open(args.image).convert("RGBA"), seed=args.seed)
    trimesh.Trimesh(vertices=mesh.vertices, faces=mesh.faces, process=False).export(args.out)


if __name__ == "__main__":
    main()
