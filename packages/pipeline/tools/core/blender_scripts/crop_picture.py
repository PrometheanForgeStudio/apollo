"""Part of a picture, enlarged, with the colours in it.

    blender -b --factory-startup --python-exit-code 1 --python crop_picture.py -- picture out.png out.json l t r b
"""

import json
import sys
from pathlib import Path

import bpy
import numpy as np

picture, out, report, *box = sys.argv[sys.argv.index("--") + 1:]
left, top, right, bottom = (float(v) for v in box)
image = bpy.data.images.load(picture)
width, height = image.size
pixels = np.array(image.pixels[:], dtype=np.float32).reshape(height, width, 4)[::-1]    # top row first
x0, x1, y0, y1 = int(left * width), int(round(right * width)), int(top * height), int(round(bottom * height))
part = pixels[y0:max(y1, y0 + 1), x0:max(x1, x0 + 1)]
seen = part[part[..., 3] > 0.5][:, :3]
colours = []
if len(seen):
    keys, inverse, counts = np.unique((seen * 15.999).astype(int), axis=0, return_inverse=True, return_counts=True)
    for i in np.argsort(counts)[::-1][:8]:
        mean = seen[inverse.ravel() == i].mean(axis=0)
        colours.append({"hex": "#%02x%02x%02x" % tuple(int(round(v * 255)) for v in mean),
                        "share": round(float(counts[i]) / len(seen), 3)})
times = max(1, int(1000 // max(part.shape[:2])))
big = np.repeat(np.repeat(part, times, axis=0), times, axis=1)
made = bpy.data.images.new("crop", big.shape[1], big.shape[0], alpha=True)
made.pixels = np.ascontiguousarray(big[::-1]).ravel().tolist()
made.filepath_raw, made.file_format = out, "PNG"
made.save()
Path(report).write_text(json.dumps({"picture_px": [width, height], "crop_px": [x0, y0, x1, y1],
                                    "opaque_share": round(len(seen) / max(1, part.shape[0] * part.shape[1]), 3),
                                    "colours": colours}), encoding="utf-8")
