"""Follow one thing through a video with SAM 2.1, in the AI environment: `track.py <args.json>`.

Writes a black and white mask for each frame, and where the thing is in it.
"""

import json
import sys
from pathlib import Path

import numpy as np
import torch
from PIL import Image
from transformers import Sam2VideoModel, Sam2VideoProcessor


def main() -> None:
    a = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    frames = [Image.open(f).convert("RGB") for f in sorted(Path(a["frames"]).glob("*.png"))]
    width, height = frames[0].size
    device = "mps" if torch.backends.mps.is_available() else "cpu"
    processor = Sam2VideoProcessor.from_pretrained(a["model"])
    model = Sam2VideoModel.from_pretrained(a["model"]).to(device)
    start = min(a["frame"], len(frames) - 1)
    session = processor.init_video_session(video=frames, inference_device=device, video_storage_device="cpu",
                                           processing_device="cpu", dtype=torch.float32)
    point = [a["point"][0] * (width - 1), a["point"][1] * (height - 1)]
    processor.add_inputs_to_inference_session(inference_session=session, frame_idx=start, obj_ids=1,
                                              input_points=[[[point]]], input_labels=[[[1]]])
    found = {}

    def keep(output) -> None:
        mask = processor.post_process_masks([output.pred_masks], original_sizes=[[height, width]], binarize=False)[0]
        found[output.frame_idx] = (mask[0, 0] > 0).cpu().numpy()

    with torch.inference_mode():
        keep(model(inference_session=session, frame_idx=start))
        for backwards in (False, True):
            for output in model.propagate_in_video_iterator(session, start_frame_idx=start, reverse=backwards):
                keep(output)
    boxes = []
    for n in range(len(frames)):
        mask = found.get(n, np.zeros((height, width), bool))
        Image.fromarray(mask.astype(np.uint8) * 255).save(Path(a["masks"]) / f"{n + 1:05d}.png")
        rows, columns = np.nonzero(mask)
        boxes.append([int(columns.min()), int(rows.min()), int(columns.max()) + 1, int(rows.max()) + 1]
                     if len(rows) else None)
        print(f"[track] frame {n + 1} of {len(frames)}", flush=True)
    Path(a["report"]).write_text(json.dumps({"size": [width, height], "boxes": boxes}), encoding="utf-8")


if __name__ == "__main__":
    main()
