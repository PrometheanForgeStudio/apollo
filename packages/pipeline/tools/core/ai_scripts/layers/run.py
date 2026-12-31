"""Take a design apart into layers, in the AI environment: `run.py <args.json>`.

LayerD's loop: find what lies on top (its matting model), lift it off, paint in what was behind
(LaMa, run by the vision environment), and look again.
"""

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import torch
from PIL import Image, ImageChops, ImageFilter
from transformers import AutoModelForImageSegmentation, PreTrainedModel

SIZE = 1024
MEAN, STD = np.array([0.485, 0.456, 0.406], np.float32), np.array([0.229, 0.224, 0.225], np.float32)


def matte(model, device: str, picture: Image.Image) -> Image.Image:
    """How much of each pixel belongs to the top layer."""
    pixels = (np.asarray(picture.resize((SIZE, SIZE), Image.LANCZOS), np.float32) / 255 - MEAN) / STD
    tensor = torch.from_numpy(pixels).permute(2, 0, 1)[None].to(device)
    with torch.no_grad():
        out = model(tensor.half() if device == "mps" else tensor)
    top = (out[-1] if isinstance(out, (list, tuple)) else out).sigmoid()[0, 0].float().cpu().numpy()
    return Image.fromarray((top * 255).round().astype(np.uint8)).resize(picture.size, Image.BILINEAR)


def near(mask: Image.Image) -> Image.Image:
    """The mask grown by some 4% of the picture, roughly: grown small and scaled back up."""
    small = mask.resize((max(1, mask.width // 8), max(1, mask.height // 8)), Image.BILINEAR)
    grown = small.point(lambda v: 255 if v else 0).filter(ImageFilter.MaxFilter(2 * (max(small.size) // 25) + 1))
    return grown.resize(mask.size, Image.NEAREST)


def main() -> None:
    a = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    out = Path(a["out"])
    device = "mps" if torch.backends.mps.is_available() else "cpu"
    # The model's code predates transformers 5, which looks for this on every model; it ties no weights.
    PreTrainedModel.all_tied_weights_keys = {}
    model = AutoModelForImageSegmentation.from_pretrained(a["repo"], revision=a["revision"], trust_remote_code=True,
                                                          local_files_only=True)
    model.to(device).eval()
    if device == "mps":
        model.half()

    current = Image.open(a["image"]).convert("RGB")
    painted = Image.new("L", current.size)  # what has been painted in so far
    for number in range(1, a["most"] + 1):
        alpha = matte(model, device, current)
        covered = np.asarray(alpha) > 127
        if not 0.001 < covered.mean() < 0.98:  # nothing on top, or nothing left behind it
            break
        layer = current.convert("RGBA")
        layer.putalpha(alpha)
        layer.save(out / f"layer_{number}.png")
        # A little wider than the layer, so that its soft edge is painted over too.
        hole = alpha.point(lambda v: 255 if v > 8 else 0).filter(ImageFilter.MaxFilter(2 * (max(current.size) // 100) + 3))
        # What was painted in beside this layer may have continued it: paint that again too.
        hole = ImageChops.lighter(hole, ImageChops.multiply(painted, near(hole)))
        painted = ImageChops.lighter(painted, hole)
        current.save(out / "behind.png")
        hole.save(out / "hole.png")
        request = out / "inpaint.json"
        request.write_text(json.dumps({"action": "inpaint", "image": str(out / "behind.png"),
                                       "mask": str(out / "hole.png"), "model": a["lama"], "out": str(out)}))
        subprocess.run([a["vision_python"], "-I", a["vision_script"], str(request)], check=True)
        current = Image.open(out / "inpainted.png").convert("RGB")
        print(f"[layers] lifted layer {number}", flush=True)
    current.save(out / "background.png")
    for name in ("behind.png", "hole.png", "inpaint.json", "inpainted.png"):
        (out / name).unlink(missing_ok=True)


if __name__ == "__main__":
    main()
