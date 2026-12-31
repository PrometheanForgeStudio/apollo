"""Paint a raw Pixal3D model with the pixels of the picture it was made from.

Run in the AI venv (numpy, Pillow, SciPy, OpenCV): run.py <model.glb> <views folder> <out.glb>
The views folder holds the engine's transforms.json and the picture it names.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import photo_paint as pp  # noqa: E402


def main() -> int:
    model, views_dir, output = (Path(a) for a in sys.argv[1:4])
    positions, uvs, faces, texture = pp.read_glb(model)
    views, mesh_scale = pp.load_views(views_dir)
    reports: list = []
    painted, weight = pp.paint_texture(texture, positions, uvs, faces, views, mesh_scale,
                                       settings=pp.Settings(), align_reports=reports)
    for view, report in zip(views, reports):
        print(f"PIXEL_MATCH align {view.name} {report.iou_before:.4f} {report.iou_after:.4f}")
    output.write_bytes(pp.replace_base_colour(model.read_bytes(), pp.encode_png(painted)))
    print(f"PIXEL_MATCH share {float((weight > 0.5).mean()):.4f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
