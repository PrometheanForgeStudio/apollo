"""Apply spot fixes to a processed model. Run in the AI venv (NumPy, Pillow, SciPy, OpenCV).

    run.py <job.json>

The job names the model, the output, the spots ({mode, point, size, strength}) and, for
repainting, the folder of cameras and pictures and the 4x4 that placed the engine's mesh.
"""

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "pixel_match")]

import numpy as np  # noqa: E402

import spot_fix  # noqa: E402

# Blender's axes from glTF's: (x, y, z) -> (x, -z, y).
AXES = np.array([[1.0, 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, 0], [0, 0, 0, 1]])


def main() -> int:
    job = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    model = Path(job["model"])
    height = spot_fix.model_height(model)
    spots = [{"mode": s["mode"], "point": np.array(s["point"], float), "strength": s["strength"],
              "radius": spot_fix.RADII[s["size"]] * height} for s in job["spots"]]
    views, to_camera = job.get("views"), None
    if views:
        placement = AXES.T @ np.array(job["placement"], float) @ AXES      # in glTF's axes
        back = np.linalg.inv(placement)
        half_turn = np.array([-1.0, 1.0, -1.0])                             # the engine's mesh faces back

        def to_camera(points):
            return (points @ back[:3, :3].T + back[:3, 3]) * half_turn

    reports = spot_fix.apply_spots(model, Path(job["output"]), spots, Path(views) if views else None, to_camera)
    print("SPOT_FIX " + json.dumps(reports))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
