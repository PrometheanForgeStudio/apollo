"""Move a mouth to speech with MuseTalk 1.5, in the AI environment: `run.py <args.json>`.

`{"models": folder, "frames": folder, "faces": json, "audio": 16 kHz mono wav, "fps", "out": folder}`.
The video is repeated back and forth when the speech is longer. Only the lower face is replaced.
"""

import json
import math
import sys
import wave
from pathlib import Path

import numpy as np
import torch
from diffusers import AutoencoderKL, UNet2DConditionModel
from PIL import Image, ImageDraw, ImageFilter
from transformers import WhisperFeatureExtractor, WhisperModel

BATCH, MOST = 4, 750


def heard(models: Path, path: str, fps: int, device: str) -> torch.Tensor:
    """For each frame of video, the Whisper features around that moment: (frames, 50, 384)."""
    with wave.open(path) as sound:
        samples = np.frombuffer(sound.readframes(sound.getnframes()), np.int16).astype(np.float32) / 32768
    extractor = WhisperFeatureExtractor.from_pretrained(models / "whisper")
    whisper = WhisperModel.from_pretrained(models / "whisper").to(device).eval()
    parts = []
    for start in range(0, len(samples), 30 * 16000):
        mel = extractor(samples[start:start + 30 * 16000], return_tensors="pt", sampling_rate=16000).input_features
        parts.append(torch.stack(whisper.encoder(mel.to(device), output_hidden_states=True).hidden_states, dim=2))
    features = torch.cat(parts, dim=1)[:, : math.floor(len(samples) / 16000 * 50)]
    step = 50 / fps
    pad = math.ceil(step)
    features = torch.cat([torch.zeros_like(features[:, :pad * 2]), features,
                          torch.zeros_like(features[:, :pad * 6])], dim=1)
    count = min(MOST, math.floor(len(samples) / 16000 * fps))
    if not count:
        raise SystemExit("the audio is too short")
    return torch.cat([features[:, int(n * step):int(n * step) + 10] for n in range(count)]).flatten(1, 2)


def positions(length: int, width: int = 384) -> torch.Tensor:
    at = torch.arange(length, dtype=torch.float32)[:, None]
    rate = torch.exp(torch.arange(0, width, 2, dtype=torch.float32) * (-math.log(10000.0) / width))
    out = torch.zeros(length, width)
    out[:, 0::2], out[:, 1::2] = torch.sin(at * rate), torch.cos(at * rate)
    return out


def blend(frame: Image.Image, mouth: Image.Image, face: dict) -> Image.Image:
    """The new mouth on the old picture: inside the face, below the middle of its box, soft edged."""
    x0, y0, x1, y1 = face["box"]
    laid = frame.copy()
    laid.paste(mouth.resize((x1 - x0, y1 - y0), Image.LANCZOS), (x0, y0))
    mask = Image.new("L", frame.size, 0)
    ImageDraw.Draw(mask).polygon([tuple(p) for p in face["outline"]], fill=255)
    ImageDraw.Draw(mask).rectangle((0, 0, frame.width, (y0 + y1) // 2), fill=0)
    return Image.composite(laid, frame, mask.filter(ImageFilter.GaussianBlur(max(1, (x1 - x0) * 0.04))))


def main() -> None:
    a = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    models = Path(a["models"])
    device = "mps" if torch.backends.mps.is_available() else "cuda" if torch.cuda.is_available() else "cpu"
    paths = sorted(Path(a["frames"]).glob("*.png"))
    faces = json.loads(Path(a["faces"]).read_text(encoding="utf-8"))
    if not any(faces):
        raise SystemExit("no face was found")
    with torch.inference_mode():
        sound = heard(models, a["audio"], a["fps"], device)
        vae = AutoencoderKL.from_pretrained(models / "vae", local_files_only=True).to(device).eval()
        config = json.loads((models / "musetalk" / "musetalk.json").read_text(encoding="utf-8"))
        unet = UNet2DConditionModel(**config)
        unet.load_state_dict(torch.load(models / "musetalk" / "unet.pth", map_location="cpu", weights_only=True))
        unet.to(device).eval()
        scale = vae.config.scaling_factor

        def encode(picture: torch.Tensor) -> torch.Tensor:
            return vae.encode((picture - 0.5) / 0.5).latent_dist.mode() * scale

        round_trip = list(range(len(paths))) + list(range(len(paths) - 1, -1, -1))
        order = [round_trip[n % len(round_trip)] for n in range(len(sound))]
        ready: dict[int, torch.Tensor] = {}
        for n in set(order):
            if faces[n]:
                crop = Image.open(paths[n]).convert("RGB").crop(faces[n]["box"]).resize((256, 256), Image.LANCZOS)
                x = torch.from_numpy(np.asarray(crop, np.float32) / 255).permute(2, 0, 1)[None].to(device)
                hidden = x.clone()
                hidden[:, :, 128:] = 0  # the lower half is what it must draw
                ready[n] = torch.cat([encode(hidden), encode(x)], dim=1)
        where = positions(sound.shape[1]).to(device)
        out = Path(a["out"])
        for start in range(0, len(order), BATCH):
            batch = [(start + i, n) for i, n in enumerate(order[start:start + BATCH])]
            with_face = [(at, n) for at, n in batch if n in ready]
            drawn = []
            if with_face:
                latents = torch.cat([ready[n] for _, n in with_face])
                spoken = torch.stack([sound[at] for at, _ in with_face]) + where
                made = unet(latents, torch.tensor([0], device=device), encoder_hidden_states=spoken).sample
                pixels = (vae.decode(made / scale).sample / 2 + 0.5).clamp(0, 1)
                drawn = (pixels.permute(0, 2, 3, 1).cpu().numpy() * 255).round().astype(np.uint8)
            mouths = {at: Image.fromarray(d) for (at, _), d in zip(with_face, drawn)}
            for at, n in batch:
                frame = Image.open(paths[n]).convert("RGB")
                if at in mouths:
                    frame = blend(frame, mouths[at], faces[n])
                frame.save(out / f"{at + 1:05d}.png")
            print(f"[lipsync] frame {min(start + BATCH, len(order))} of {len(order)}", flush=True)


if __name__ == "__main__":
    main()
