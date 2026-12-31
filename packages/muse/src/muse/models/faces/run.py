"""Find the largest face in each picture, and restore it, in the vision environment: `run.py <args.json>`.

`{"action": "find"|"restore", "frames": folder, "landmarker": file, "out": file|folder, "model": file,
"amount": 0..1}`. `find` writes, per picture, the five points a face is aligned by, the outline of the
face and the box a mouth model takes.
"""

import json
import sys
from pathlib import Path

import cv2
import mediapipe
import numpy as np
from mediapipe.tasks import python as tasks
from mediapipe.tasks.python import vision
from PIL import Image

# Where the five points sit in the 512-pixel face GFPGAN was trained on (FFHQ).
TEMPLATE = np.array([[192.98, 239.95], [318.90, 240.19], [256.63, 314.02], [201.26, 371.41],
                     [313.09, 371.15]], np.float32)
FIVE = [(33, 133), (362, 263), (1,), (61,), (291,)]  # eyes, nose tip, mouth corners
OUTLINE = [10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400, 377, 152,
           148, 176, 149, 150, 136, 172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109]
NOSE_BRIDGE, CHIN = 5, 152


def find(a: dict) -> list[dict | None]:
    options = vision.FaceLandmarkerOptions(base_options=tasks.BaseOptions(model_asset_path=a["landmarker"]),
                                           num_faces=4)
    found = []
    with vision.FaceLandmarker.create_from_options(options) as landmarker:
        for path in sorted(Path(a["frames"]).glob("*.png")):
            picture = np.ascontiguousarray(Image.open(path).convert("RGB"))
            height, width = picture.shape[:2]
            faces = landmarker.detect(mediapipe.Image(image_format=mediapipe.ImageFormat.SRGB,
                                                      data=picture)).face_landmarks
            if not faces:
                found.append(None)
                continue
            points = max((np.array([[p.x * width, p.y * height] for p in face], np.float32) for face in faces),
                         key=lambda p: float(np.prod(p.max(0) - p.min(0))))
            middle, chin = points[NOSE_BRIDGE][1], points[CHIN][1]
            # as MuseTalk frames a face: as far above the middle of the nose as the chin is below it
            box = [points[OUTLINE, 0].min(), middle - (chin - middle), points[OUTLINE, 0].max(), chin + 10]
            box = [int(max(0, box[0])), int(max(0, box[1])), int(min(width, box[2])), int(min(height, box[3]))]
            found.append({"five": [points[list(i)].mean(0).tolist() for i in FIVE],
                          "outline": points[OUTLINE].tolist(), "box": box})
    return found


def restore(a: dict) -> None:
    import onnxruntime

    session = onnxruntime.InferenceSession(a["model"], providers=["CPUExecutionProvider"])
    paths = sorted(Path(a["frames"]).glob("*.png"))
    edge = np.zeros((512, 512), np.float32)
    edge[40:-40, 40:-40] = 1
    edge = cv2.GaussianBlur(edge, (81, 81), 0) * float(a["amount"])
    done = 0
    for number, (path, face) in enumerate(zip(paths, find(a)), 1):
        picture = Image.open(path)
        alpha = picture.getchannel("A") if "A" in picture.getbands() else None
        picture = np.asarray(picture.convert("RGB"), np.float32)
        if face:
            to, _ = cv2.estimateAffinePartial2D(np.array(face["five"], np.float32), TEMPLATE, method=cv2.LMEDS)
            aligned = cv2.warpAffine(picture, to, (512, 512), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)
            given = (aligned.clip(0, 255) / 127.5 - 1).transpose(2, 0, 1)[None].astype(np.float32)
            made = session.run(None, {session.get_inputs()[0].name: given})[0][0]
            made = (made.transpose(1, 2, 0).clip(-1, 1) + 1) * 127.5
            back = cv2.invertAffineTransform(to)
            size = (picture.shape[1], picture.shape[0])
            weight = cv2.warpAffine(edge, back, size)[..., None]
            picture = picture * (1 - weight) + cv2.warpAffine(made, back, size, flags=cv2.INTER_CUBIC) * weight
            done += 1
        result = Image.fromarray(picture.clip(0, 255).astype(np.uint8))
        if alpha:
            result.putalpha(alpha)
        result.save(Path(a["out"]) / path.name)
        print(f"[faces] frame {number} of {len(paths)}", flush=True)
    if not done:
        raise SystemExit("no face was found")


if __name__ == "__main__":
    asked = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    if asked["action"] == "find":
        Path(asked["out"]).write_text(json.dumps(find(asked)), encoding="utf-8")
    else:
        restore(asked)
