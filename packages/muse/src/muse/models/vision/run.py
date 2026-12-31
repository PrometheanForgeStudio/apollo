"""Depth, normals, body pose and inpainting in the vision environment (`muse.models.vision.install`): `run.py <args.json>`."""

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

LANDMARKS = {"left_ear": 7, "right_ear": 8, "left_shoulder": 11, "right_shoulder": 12, "left_elbow": 13,
             "right_elbow": 14, "left_wrist": 15, "right_wrist": 16, "left_index": 19, "right_index": 20,
             "left_hip": 23, "right_hip": 24, "left_knee": 25, "right_knee": 26, "left_ankle": 27,
             "right_ankle": 28, "left_foot_index": 31, "right_foot_index": 32}
BONES = [(11, 12), (11, 13), (13, 15), (12, 14), (14, 16), (11, 23), (12, 24), (23, 24), (23, 25), (25, 27),
         (24, 26), (26, 28), (27, 31), (28, 32), (15, 19), (16, 20), (0, 7), (0, 8)]
MOST_FRAMES = 900


def depth(a: dict, out: Path) -> None:
    import onnxruntime

    picture = Image.open(a["image"]).convert("RGB")
    scale = 518 / max(picture.size)
    size = tuple(max(14, round(side * scale / 14) * 14) for side in picture.size)
    pixels = np.asarray(picture.resize(size, Image.BICUBIC), dtype=np.float32).transpose(2, 0, 1)[None]
    session = onnxruntime.InferenceSession(a["model"], providers=["CPUExecutionProvider"])
    far, normal = session.run(["predicted_depth", "predicted_normal"], {"pixel_values": pixels})
    far = far[0]
    low, high = np.percentile(far, (1, 99))
    near = 1 - np.clip((far - low) / max(high - low, 1e-6), 0, 1)  # near is white
    Image.fromarray((near * 255).astype(np.uint8)).resize(picture.size, Image.BICUBIC).save(out / "depth.png")
    # The model's axes are right, down, away; a normal map's are right, up, toward the viewer.
    n = normal[0] * np.array([1, -1, -1], dtype=np.float32)[:, None, None]
    n /= np.maximum(np.linalg.norm(n, axis=0, keepdims=True), 1e-6)
    Image.fromarray(((n.transpose(1, 2, 0) + 1) * 127.5).clip(0, 255).astype(np.uint8)).resize(
        picture.size, Image.BICUBIC).save(out / "normal.png")


def inpaint(a: dict, out: Path) -> None:
    """LaMa paints what was behind the white of the mask; every other pixel stays as it was."""
    import onnxruntime

    picture, mask = Image.open(a["image"]).convert("RGB"), Image.open(a["mask"]).convert("L")
    pixels = np.asarray(picture.resize((512, 512), Image.BICUBIC), dtype=np.float32).transpose(2, 0, 1)[None] / 255
    hole = (np.asarray(mask.resize((512, 512), Image.BILINEAR)) > 0).astype(np.float32)[None, None]
    session = onnxruntime.InferenceSession(a["model"], providers=["CPUExecutionProvider"])
    painted = session.run(None, {"image": pixels, "mask": hole})[0][0]
    painted = Image.fromarray(painted.transpose(1, 2, 0).clip(0, 255).astype(np.uint8))
    Image.composite(painted.resize(picture.size, Image.BICUBIC), picture, mask).save(out / "inpainted.png")


def landmarker(a: dict, video: bool):
    from mediapipe.tasks.python import BaseOptions
    from mediapipe.tasks.python.vision import PoseLandmarker, PoseLandmarkerOptions, RunningMode

    return PoseLandmarker.create_from_options(PoseLandmarkerOptions(
        base_options=BaseOptions(model_asset_path=a["model"]),
        running_mode=RunningMode.VIDEO if video else RunningMode.IMAGE))


def named(world) -> dict:
    """The model's points (x right in the picture, y down, z away) with Y up and the person facing +Z."""
    return {name: [world[i].x, -world[i].y, -world[i].z] for name, i in LANDMARKS.items()}


def pose(a: dict, out: Path) -> None:
    import mediapipe as mp

    picture = Image.open(a["image"]).convert("RGB")
    with landmarker(a, video=False) as finder:
        found = finder.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.asarray(picture)))
    if not found.pose_landmarks:
        sys.exit("vision: no person was found in the picture")
    points = [(p.x * picture.width, p.y * picture.height) for p in found.pose_landmarks[0]]
    drawn = Image.new("RGB", picture.size, "black")
    pen = ImageDraw.Draw(drawn)
    width = max(2, max(picture.size) // 160)
    for start, end in BONES:
        pen.line([points[start], points[end]], fill="white", width=width)
    for x, y in points:
        pen.ellipse([x - width, y - width, x + width, y + width], fill=(255, 80, 80))
    drawn.save(out / "pose.png")
    (out / "pose.json").write_text(json.dumps({
        "picture_px": [round(x) for x in picture.size],
        "points_px": {n: [round(points[i][0]), round(points[i][1])] for n, i in LANDMARKS.items()},
        "points_m": {n: [round(v, 4) for v in p] for n, p in named(found.pose_world_landmarks[0]).items()},
    }, indent=1), encoding="utf-8")


def motion(a: dict, out: Path) -> None:
    import cv2
    import mediapipe as mp

    video = cv2.VideoCapture(a["video"])
    rate = video.get(cv2.CAP_PROP_FPS) or 30.0
    step = max(1, round(rate / 30))
    frames, number, last = [], 0, None
    with landmarker(a, video=True) as finder:
        while len(frames) < MOST_FRAMES:
            read, picture = video.read()
            if not read:
                break
            if number % step == 0:
                rgb = cv2.cvtColor(picture, cv2.COLOR_BGR2RGB)
                found = finder.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb),
                                                int(number * 1000 / rate))
                if found.pose_world_landmarks:
                    last = named(found.pose_world_landmarks[0])
                if last:  # a frame without a person holds the pose before it
                    frames.append(last)
            number += 1
    if not frames:
        sys.exit("vision: no person was found in the video")
    (out / "frames.json").write_text(json.dumps({"fps": rate / step, "frames": frames}), encoding="utf-8")


def main() -> None:
    a = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    {"depth": depth, "pose": pose, "motion": motion, "inpaint": inpaint}[a["action"]](a, Path(a["out"]))


if __name__ == "__main__":
    main()
