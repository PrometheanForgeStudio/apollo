"""Put separately drawn parts back where they belong on the whole picture.

For each part a person boxed on the picture: SAM 2.1 finds what of it the picture shows, and the drawn
part is turned, sized and moved until it matches that. What other things hide is not compared. A part
given a "place" keeps it. Writes each part trimmed (<name>.png) and placement.json.

A place is {"cx", "cy"}: the middle, as shares of the picture; "size": the longest side of the upright
part as a share of the picture's longest side; "angle": degrees anticlockwise.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

SIDE = 384          # the fit works on the picture at this size
CLIP = 90.0         # a colour difference past this is just "different"
SURE = 0.5          # below this SAM 2 score, the picture's outline inside the box is used instead
MARGIN = 0.12       # how far the middle may move, as a share of the box


def seen_by_sam(picture: Image.Image, solid: np.ndarray, boxes: list, model: str, revision: str) -> list:
    """What the picture shows inside each box, or None where SAM 2 is not sure."""
    import torch
    from transformers import Sam2Model, Sam2Processor
    device = "cuda" if torch.cuda.is_available() else "mps" if torch.backends.mps.is_available() else "cpu"
    processor = Sam2Processor.from_pretrained(model, revision=revision)
    sam = Sam2Model.from_pretrained(model, revision=revision).to(device).eval()
    white = Image.new("RGBA", picture.size, "white")
    white.alpha_composite(picture)
    w, h = picture.size
    out = []
    for x0, y0, x1, y1 in boxes:
        given = processor(images=white.convert("RGB"), return_tensors="pt",
                          input_boxes=[[[x0 * w, y0 * h, x1 * w, y1 * h]]]).to(device)
        with torch.no_grad():
            got = sam(**given, multimask_output=True)
        masks = processor.post_process_masks(got.pred_masks.cpu(), given["original_sizes"])[0][0].numpy()
        scores = got.iou_scores[0, 0].cpu().numpy()
        least = 0.15 * solid[int(y0 * h):int(y1 * h) + 1, int(x0 * w):int(x1 * w) + 1].sum()
        best = max(range(len(masks)), key=lambda i: ((masks[i] & solid).sum() >= least, scores[i]))
        kept = masks[best].astype(bool) & solid
        out.append(kept if scores[best] >= SURE and kept.sum() >= least else None)
    return out


def trim(part: np.ndarray) -> np.ndarray:
    ys, xs = np.nonzero(part[..., 3] > 128)
    if not len(xs):
        raise ValueError("a drawn part is empty after removing its background")
    return part[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


def turn(part: np.ndarray, angle: int) -> np.ndarray:
    h, w = part.shape[:2]
    c, s = abs(np.cos(np.radians(angle))), abs(np.sin(np.radians(angle)))
    nw, nh = int(w * c + h * s) + 2, int(w * s + h * c) + 2
    m = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1)
    m[:, 2] += ((nw - w) / 2, (nh - h) / 2)
    return trim(cv2.warpAffine(part, m, (nw, nh), flags=cv2.INTER_LINEAR))


def fit(part: np.ndarray, box: list, seen: np.ndarray, colour: np.ndarray, solid: np.ndarray,
        most: int = 180) -> dict:
    """The angle, size and position that best explain what is seen. `colour`, `solid` and `seen` are
    the picture at the fitting size; the box is in shares of it. Turns stay within `most`
    degrees of the way the part was drawn."""
    height, width = solid.shape
    x0, y0, x1, y1 = [int(round(v * s)) for v, s in zip(box, (width, height, width, height))]
    bw, bh = max(2, x1 - x0), max(2, y1 - y0)
    shrink = min(1.0, 4 * max(bw, bh) / max(part.shape[:2]))
    small = cv2.resize(part, None, fx=shrink, fy=shrink, interpolation=cv2.INTER_AREA)
    total = max(1, seen.sum())
    turned: dict[int, np.ndarray] = {}

    def look(angle: int, grow: float, dx: float, dy: float) -> tuple:
        if angle not in turned:
            turned[angle] = turn(small, angle)
        now = turned[angle]
        fit_w, fit_h = bw / now.shape[1], bh / now.shape[0]
        shape = max(fit_w, fit_h) / min(fit_w, fit_h)      # 1 when the turned part has the box's shape
        f = np.sqrt(fit_w * fit_h) * grow
        t = cv2.resize(now, None, fx=f, fy=f, interpolation=cv2.INTER_AREA)
        th, tw = t.shape[:2]
        cx, cy = x0 + bw / 2 + dx * bw, y0 + bh / 2 + dy * bh
        px, py = int(round(cx - tw / 2)), int(round(cy - th / 2))
        a, b = max(0, -px), max(0, -py)
        c, d = min(tw, width - px), min(th, height - py)
        body = t[..., 3] > 128
        if c <= a or d <= b or body.sum() < 4:
            return (1e9, angle, grow, dx, dy, f, cx, cy)
        mine = body[b:d, a:c]
        here = (slice(py + b, py + d), slice(px + a, px + c))
        over = mine & seen[here]
        diff = np.abs(t[b:d, a:c, :3].astype(np.float32) - colour[here]).mean(axis=-1)
        error = float(np.minimum(diff, CLIP)[over].mean() / CLIP) if over.sum() > 3 else 1.0
        missed = 1 - over.sum() / total                     # seen in the picture, not covered
        spill = (mine & ~solid[here]).sum() / body.sum()    # outside the whole picture
        score = error + missed + 0.8 * spill + 0.3 * (shape - 1) + 0.2 * abs(angle) / 180
        return (float(score), angle, grow, dx, dy, f, cx, cy)

    shifts = np.linspace(-MARGIN, MARGIN, 5)
    found = sorted((look(a, g, dx, dy) for a in range(-most, most + 1, 5) for g in (0.9, 1.0, 1.1)
                    for dx in shifts for dy in shifts), key=lambda r: r[0])[:12]
    best = found[0]
    moves = ((3, 0, 0, 0), (-3, 0, 0, 0), (0, .05, 0, 0), (0, -.05, 0, 0),
             (0, 0, .04, 0), (0, 0, -.04, 0), (0, 0, 0, .04), (0, 0, 0, -.04))
    for here in found:
        for step in (1.0, 0.5, 0.25):
            moved = True
            while moved:
                moved = False
                for da, dg, ddx, ddy in moves:
                    _, angle, grow, dx, dy = here[:5]
                    other = look(min(most, max(-most, angle + int(round(da * step)))), min(1.2, max(0.8, grow + dg * step)),
                                 dx + ddx * step, dy + ddy * step)
                    if other[0] < here[0] - 1e-4:
                        here, moved = other, True
        best = min(best, here, key=lambda r: r[0])
    score, angle, _, _, _, f, cx, cy = best
    return {"cx": cx / width, "cy": cy / height, "angle": angle,
            "size": f * shrink * max(part.shape[:2]) / max(width, height), "score": round(score, 3)}


def place(reference: Image.Image, parts: list[dict], out: Path, model: str | None = None,
          revision: str | None = None) -> list[dict]:
    """`parts` are {"name", "image", "box", optionally "place" and "pivot"}."""
    reference = reference.convert("RGBA")
    k = SIDE / max(reference.size)
    size = (round(reference.width * k), round(reference.height * k))
    small = np.asarray(reference.resize(size, Image.Resampling.BOX))
    solid = small[..., 3] > 128
    colour = np.where(solid[..., None], small[..., :3], 255).astype(np.float32)

    looking = [p for p in parts if not p.get("place")]
    masks = [None] * len(looking)
    if looking and model:
        full = np.asarray(reference)[..., 3] > 128
        masks = seen_by_sam(reference, full, [p["box"] for p in looking], model, revision)
    seen_of = {p["name"]: m for p, m in zip(looking, masks)}

    result = []
    for part in parts:
        drawn = trim(np.asarray(Image.open(part["image"]).convert("RGBA")))
        Image.fromarray(drawn).save(out / f"{part['name']}.png")
        entry = {"name": part["name"], "image": f"{part['name']}.png", "box": part["box"],
                 "width": drawn.shape[1], "height": drawn.shape[0]}
        if part.get("pivot"):
            entry["pivot"] = part["pivot"]
        if part.get("place"):
            entry.update(part["place"], by="hand")
        else:
            mask = seen_of[part["name"]]
            if mask is None:
                x0, y0, x1, y1 = part["box"]
                seen = np.zeros_like(solid)
                seen[int(y0 * size[1]):int(y1 * size[1]) + 1, int(x0 * size[0]):int(x1 * size[0]) + 1] = True
                seen &= solid
            else:
                seen = cv2.resize(mask.astype(np.uint8) * 255, size, interpolation=cv2.INTER_AREA) > 127
            # With only the outline to go on, an upside-down leg looks like a leg: stay near the drawn way up.
            entry.update(fit(drawn, part["box"], seen, colour, solid, 180 if mask is not None else 90), by="sam2" if mask is not None else "outline")
        result.append(entry)
    return result


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("reference", type=Path)
    ap.add_argument("--parts", type=Path, required=True, help="JSON list of parts")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--model", help="SAM 2; without it the outline inside each box is used")
    ap.add_argument("--revision")
    args = ap.parse_args()
    reference = Image.open(args.reference)
    parts = place(reference, json.loads(args.parts.read_text(encoding="utf-8")), args.out, args.model, args.revision)
    (args.out / "placement.json").write_text(
        json.dumps({"canvas": list(reference.size), "parts": parts}, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
