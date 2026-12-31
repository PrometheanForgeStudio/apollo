"""Speech in the speech environment (`muse.models.speech.install`): `run.py <args.json>`.

`action` is speak, clone, transcribe or separate; each writes its files into `out`.
"""

import json
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

PAUSE_S = 0.35  # between the lines of a dialogue


def speak(a: dict, out: Path) -> None:
    from kokoro_onnx import Kokoro

    model = Kokoro(a["model"], a["voices"])
    known = set(model.get_voices())
    pieces, rate = [], 24000
    for line in filter(None, (l.strip() for l in a["text"].splitlines())):
        voice, _, said = line.partition(":")
        voice = voice.strip()
        if voice not in known:  # no speaker named: the whole line, in the chosen voice
            voice, said = a["voice"], line
        language = "en-gb" if voice.startswith("b") else "en-us"
        samples, rate = model.create(said.strip(), voice=voice, speed=a["speed"], lang=language)
        pieces += [samples, np.zeros(int(rate * PAUSE_S), dtype=samples.dtype)]
    if not pieces:
        sys.exit("speech: there is nothing to say")
    sf.write(out / "speech.wav", np.concatenate(pieces[:-1]), rate, subtype="PCM_16")


def clone(a: dict, out: Path) -> None:
    from mlx_audio.tts.utils import load_model

    if sf.info(a["reference"]).duration < 5:
        sys.exit("speech: the voice to copy must be a recording of at least 5 seconds")
    model = load_model(a["model"])
    parts = list(model.generate(text=a["text"], ref_audio=a["reference"]))
    sf.write(out / "speech.wav", np.concatenate([np.array(p.audio) for p in parts]), parts[0].sample_rate,
             subtype="PCM_16")


def transcribe(a: dict, out: Path) -> None:
    from mlx_audio.stt.utils import load_model

    heard = load_model(a["model"]).generate(a["audio"])
    (out / "text.txt").write_text(heard.text.strip(), encoding="utf-8")


def separate(a: dict, out: Path) -> None:
    from demucs_mlx.api import Separator

    model = Separator(model="htdemucs")
    _, stems = model.separate_audio_file(a["audio"])
    made = {name: np.array(samples).T for name, samples in stems.items()}
    made["instrumental"] = sum(samples for name, samples in made.items() if name != "vocals")
    for name, samples in made.items():
        sf.write(out / f"{name}.wav", np.clip(samples, -1, 1), model.samplerate, subtype="PCM_16")


def main() -> None:
    a = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    {"speak": speak, "clone": clone, "transcribe": transcribe, "separate": separate}[a["action"]](a, Path(a["out"]))


if __name__ == "__main__":
    main()
