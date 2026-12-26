"""One cut-out picture -> one textured GLB with Stable Fast 3D. Run by its own environment:

    python generate.py IMAGE OUT.glb --code DIR --model DIR --texture 1024 [--seed N]

Adapted from image-to-3dlab's sf3d_backend.py (Apache-2.0, commit 019edc4).
"""

import argparse
import os
import sys

ap = argparse.ArgumentParser()
ap.add_argument("image")
ap.add_argument("out")
ap.add_argument("--code", required=True)
ap.add_argument("--model", required=True)
ap.add_argument("--texture", type=int, default=1024)
ap.add_argument("--seed", type=int, default=0)
a = ap.parse_args()
sys.path.insert(0, a.code)
os.environ.setdefault("PYTORCH_ENABLE_MPS_FALLBACK", "1")

import numpy as np  # noqa: E402
import torch  # noqa: E402
from PIL import Image  # noqa: E402
from sf3d.system import SF3D  # noqa: E402
from sf3d.utils import resize_foreground  # noqa: E402

torch.manual_seed(a.seed)
device = "mps" if torch.backends.mps.is_available() else "cuda" if torch.cuda.is_available() else "cpu"
model = SF3D.from_pretrained(a.model, config_name="config.yaml", weight_name="model.safetensors").to(device)
model.eval()
image = resize_foreground(Image.open(a.image).convert("RGBA"), 0.85)
with torch.inference_mode():
    mesh, _ = model.run_image([image], bake_resolution=a.texture, remesh="none", vertex_count=-1)
# SF3D puts the subject's front on -Z; glTF's front, and the other engines', is +Z. A turn, not a mirror.
mesh.apply_transform(np.diag([-1.0, 1.0, -1.0, 1.0]))
mesh.export(a.out, include_normals=True)
