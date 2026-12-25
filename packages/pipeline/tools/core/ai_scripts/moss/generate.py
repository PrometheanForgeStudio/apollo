"""Run by MOSS-SoundEffect's own Python: one description to one WAV file.

    <env>/bin/python generate.py <weights dir> <request.json> <out.wav>

The weights are read from the folder given: nothing is downloaded.
"""

import json
import sys
import wave
from pathlib import Path


def main() -> None:
    weights, request, out = sys.argv[1], json.loads(Path(sys.argv[2]).read_text(encoding="utf-8")), sys.argv[3]
    import mlx.core as mx
    import numpy as np
    from moss_sfx_mlx.pipeline_mlx import MossSoundEffectPipeline

    pipe = MossSoundEffectPipeline.from_pretrained(weights)
    audio = pipe(prompt=request["prompt"], seconds=request["seconds"], seed=request["seed"],
                 num_inference_steps=request["steps"])
    samples = np.array(audio.astype(mx.float32))[0, 0]
    # The model can go past full scale: bring it under, the level is set afterwards anyway.
    samples = samples / max(1.0, float(np.abs(samples).max()))
    with wave.open(out, "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(pipe.sample_rate)
        f.writeframes((samples * 32767).astype("<i2").tobytes())


if __name__ == "__main__":
    main()
