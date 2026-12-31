"""The two steps of a hero face that need numpy, torch and trimesh. Run with the AI venv's Python.

    run.py crop  --body B --rig R --cutout C --weights W --out DIR
    run.py graft --body B --rig R --cutout C --head H --head-cutout HC --crop crop.json --out OUT.glb

The steps follow image-to-3dlab's `scripts/hero_route.py`; the maths is its `hero.py`.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

import hero

HEAD_PICTURE = 1024          # side of the upscaled head crop
TOO_BIG = 0.6                # a "head" this tall against the figure means the rig was misread


class HeroError(ValueError):
    pass


def _head(body_path: Path, rig_path: Path):
    """The body mesh, the bone of each of its vertices, and the bones that are its head."""
    import trimesh

    body = trimesh.load(body_path, force="mesh", process=False)
    positions, joints = hero.skinned_vertices(rig_path.read_bytes())
    bone = hero.regions(body.vertices, positions, joints)
    return body, bone, hero.head_bones(bone, body.vertices[:, 1])


def crop(args) -> None:
    import upscale

    body, bone, picked = _head(args.body, args.rig)
    cut = hero.load_picture(args.cutout)
    if cut.mode != "RGBA":
        raise HeroError("the picture has no cut-out")
    box = hero.picture_box(cut)
    px, py = hero.project(body.vertices[np.isin(bone, picked)], hero.frame(body.vertices, box))
    square = hero.crop_box(px, py, cut.width, cut.height)
    side, figure = square[2] - square[0], box[3] - box[2]
    if side > TOO_BIG * figure:
        raise HeroError("could not tell the head from the body: is the character standing in an A or T pose?")
    flat = Image.new("RGB", cut.size, (hero.LIGHT_GREY,) * 3)
    flat.paste(cut, mask=cut.getchannel("A"))
    piece = flat.crop(square)
    print(f"head bones {picked}, crop {square} ({side} px)")
    if side < 48:
        print(f"HERO_UNSURE the head is only {side} px wide in the picture: there is little detail to work from")
    big = upscale.upscale(upscale.load(args.weights), np.asarray(piece, dtype=np.float32) / 255.0)
    picture = Image.fromarray(np.clip(np.round(big * 255), 0, 255).astype(np.uint8))
    picture.resize((HEAD_PICTURE, HEAD_PICTURE), Image.Resampling.LANCZOS).save(args.out / "head.png")
    (args.out / "crop.json").write_text(json.dumps(
        {"crop": list(square), "head_bones": picked, "crop_px": side}, indent=2))


def _smooth_normals(part):
    """Vertex normals shared by every vertex at one place. A GLB splits vertices along texture
    seams, so normals taken per vertex shade each piece flat and the face comes out patchy."""
    _, place = np.unique(np.round(part.vertices, 6), axis=0, return_inverse=True)
    place = place.ravel()
    total = np.zeros((place.max() + 1, 3))
    weighted = part.face_normals * part.area_faces[:, None]
    for corner in range(3):
        np.add.at(total, place[part.faces[:, corner]], weighted)
    length = np.linalg.norm(total, axis=1)
    total[length == 0] = (0.0, 1.0, 0.0)
    return (total / np.where(length == 0, 1.0, length)[:, None])[place]


def _cut_height(vertices, percent):
    """A cut height in model units from a percentage of the model's height, or None for no cut."""
    if percent is None:
        return None
    return float(vertices[:, 1].min() + percent / 100 * np.ptp(vertices[:, 1]))


def graft(args) -> None:
    import trimesh

    body, bone, picked = _head(args.body, args.rig)
    head = trimesh.load(args.head, force="mesh", process=False)
    cut, crop_picture = hero.load_picture(args.cutout), hero.load_picture(args.head_cutout)
    square = tuple(json.loads(args.crop.read_text(encoding="utf-8"))["crop"])
    part_body, part_head, report = hero.graft(
        body, head, hero.picture_box(cut), hero.picture_box(crop_picture), square, crop_picture.width,
        # No liner (AssetFurnace keeps the old skull's back half under the new hair): on the first
        # real run the old skull was deeper than the new head and showed all over the back.
        bone, (cut.height, cut.width), liner=0.0, cut_at=_cut_height(body.vertices, args.neck_cut))
    # What a person needs to choose or change the cut, in the units they give it in.
    low, height = body.vertices[:, 1].min(), np.ptp(body.vertices[:, 1])
    percent = lambda y: round(float((y - low) / height * 100), 1)
    head_y = body.vertices[np.isin(bone, picked), 1]
    report["head_region_percent"] = [percent(head_y.min()), percent(head_y.max())]
    report["neck_cut_percent"] = args.neck_cut
    # The head's metal and roughness follow the body's own head, or the two look like two things.
    real = np.flatnonzero(np.isin(bone, picked))
    reach = 0.02 * float(np.ptp(body.vertices[real, 1]))
    head_idx, body_idx = hero.paired_points(part_head.vertices, body.vertices[real], reach)
    head_mat, body_mat = part_head.visual.material, body.visual.material
    head_tex = getattr(head_mat, "metallicRoughnessTexture", None)
    body_tex = getattr(body_mat, "metallicRoughnessTexture", None)
    if head_tex is not None and body_tex is not None and len(head_idx):
        matched, how = hero.match_to_body(
            head_tex, hero.sample_texture(head_tex, part_head.visual.uv[head_idx]),
            hero.sample_texture(body_tex, body.visual.uv[real][body_idx]), (1, 2))
        head_mat.metallicRoughnessTexture = matched
        head_mat.metallicFactor = head_mat.roughnessFactor = 1.0
        report["material_match"] = how
    if not 0.85 < report["scale_to_real_head"] < 1.15:
        print(f"HERO_UNSURE the new head was scaled by {report['scale_to_real_head']} to fit: check the join")
    scene = trimesh.Scene()
    for name, part in (("Body", part_body), ("Head", part_head)):
        part.visual.material.name = name.lower()
        part.vertex_normals = _smooth_normals(part)          # without normals glTF renders flat
        scene.add_geometry(part, node_name=name, geom_name=name)
    scene.export(args.out, include_normals=True)
    args.out.with_suffix(".json").write_text(json.dumps(report, indent=2))
    print(f"graft {report}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="step", required=True)
    for step, extra in (("crop", ("weights",)), ("graft", ("head", "head-cutout", "crop"))):
        parser = sub.add_parser(step)
        for name in ("body", "rig", "cutout", "out", *extra):
            parser.add_argument(f"--{name}", type=Path, required=True)
        if step == "graft":
            parser.add_argument("--neck-cut", type=float, help="cut height, percent of the model's height")
    args = ap.parse_args()
    try:
        (crop if args.step == "crop" else graft)(args)
    except ValueError as e:
        print(f"HERO_ERROR {e}")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
