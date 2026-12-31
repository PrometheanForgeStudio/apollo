"""Procedural sound effects in the sfxr tradition: oscillators, noise and envelopes.

No model and no download, on any machine. Good for interface and retro game sounds; it does not
make realistic ones. The same preset and seed give the same file.
"""

from __future__ import annotations

import math
import random
from array import array

from tools.core import sound
from tools.core.licensing import LicenceRecord
from tools.core.providers import Capability, Provider, ProviderStatus, Requirements, StageContext, StageOutput

RATE = 48000
PRESETS = ("click", "confirm", "cancel", "pickup", "jump", "laser", "hit", "explosion", "powerup")


def _tone(wave: str, seconds: float, pitch, *, attack: float = 0.003, decay: float = 4.0,
          noise_rng: random.Random | None = None) -> list[float]:
    """One voice. `pitch(t)` is its frequency in Hz at t = 0..1; `decay` is how fast it dies away."""
    n = max(1, int(seconds * RATE))
    out, phase, held = [], 0.0, 0.0
    for i in range(n):
        t = i / n
        before = int(phase * 8)
        phase += pitch(t) / RATE
        if wave == "square":
            v = 0.6 if phase % 1 < 0.5 else -0.6
        elif wave == "saw":
            v = 2 * (phase % 1) - 1
        elif wave == "noise":
            # Held random steps: the pitch sets how rough the noise sounds.
            if int(phase * 8) != before or i == 0:
                held = noise_rng.uniform(-1, 1)
            v = held
        else:
            v = math.sin(2 * math.pi * phase)
        envelope = min(1.0, i / (attack * RATE)) * math.exp(-decay * t) * min(1.0, (n - i) / (0.005 * RATE))
        out.append(v * envelope)
    return out


def _mix(*voices: list[float]) -> list[float]:
    out = [0.0] * max(len(v) for v in voices)
    for v in voices:
        for i, x in enumerate(v):
            out[i] += x
    return out


def render(preset: str, seed: int) -> array:
    """The preset's samples (mono, 16-bit), varied by the seed."""
    if preset not in PRESETS:
        raise ValueError(f"preset must be one of {', '.join(PRESETS)}, not {preset!r}")
    rng = random.Random(f"{preset}:{seed}")
    vary = lambda low, high: rng.uniform(low, high)     # noqa: E731
    if preset == "click":
        f = vary(900, 2200)
        data = _tone("sine", vary(0.03, 0.06), lambda t: f * (1 - 0.3 * t), attack=0.001, decay=6)
    elif preset in ("confirm", "cancel", "pickup"):
        base = vary(700, 1100) if preset == "pickup" else vary(420, 640)
        ratio = vary(1.25, 1.6)
        first, second = (base, base * ratio) if preset != "cancel" else (base * ratio, base)
        shape = "square" if preset == "pickup" else "sine"
        data = (_tone(shape, vary(0.05, 0.09), lambda t: first, decay=1)
                + _tone(shape, vary(0.12, 0.25), lambda t: second, decay=4))
    elif preset == "jump":
        start, rise = vary(180, 320), vary(1.8, 3.0)
        data = _tone("square", vary(0.16, 0.3), lambda t: start * (1 + rise * t), decay=2.5)
    elif preset == "laser":
        start, end = vary(1200, 2400), vary(120, 300)
        data = _tone(rng.choice(("square", "saw")), vary(0.14, 0.32), lambda t: start * (end / start) ** t, decay=2.5)
    elif preset == "hit":
        seconds, low = vary(0.12, 0.22), vary(90, 180)
        data = _mix(_tone("noise", seconds, lambda t: 1800 * (1 - 0.8 * t), attack=0.001, decay=7, noise_rng=rng),
                    _tone("sine", seconds, lambda t: low * (1 - 0.6 * t), attack=0.001, decay=5))
    elif preset == "explosion":
        seconds, start, low = vary(0.8, 1.5), vary(500, 1100), vary(40, 70)
        data = _mix(_tone("noise", seconds, lambda t: start * (1 - 0.85 * t), decay=3.5, noise_rng=rng),
                    _tone("sine", seconds, lambda t: low * (1 - 0.4 * t), decay=4))
    else:                                               # powerup
        base, step, data = vary(260, 420), vary(1.18, 1.35), []
        for n in range(5):
            data += _tone("square", vary(0.06, 0.09), lambda t, f=base * step ** n: f * (1 + 0.04 * t), decay=1.5)
    top = max(abs(v) for v in data) or 1.0
    return array("h", (round(v / top * 0.8 * 32767) for v in data))


class ProceduralSfx(Provider):
    order = 270
    id = "sfx-synth"
    name = "Built-in sound synthesiser"
    homepage = "docs/PIPELINES.md"
    kind = "local-process"
    capabilities = [Capability("audio.generate.sfx", "Retro and interface sound effects from a preset and a seed",
                               inputs={"preset": "text", "seed": "int"}, outputs={"audio": "audio.wav"})]
    requirements = Requirements(accelerators=("cpu",), evidence="stdlib synthesis; a second of audio takes under a second")
    licences = [LicenceRecord("Apollo sound synthesiser", "commercial-clear",
                              output_terms="made by Apollo's own code from a preset and a seed",
                              source_url="packages/pipeline/tools/core/providers/sfx_synth.py",
                              verified_on="2026-12-25")]

    def detect(self) -> ProviderStatus:
        return ProviderStatus(True, version="builtin", message="built in")

    def run(self, ctx: StageContext) -> StageOutput:
        preset, seed = ctx.params["preset"], int(ctx.params["seed"])
        out = ctx.work_dir / "sfx.wav"
        sound.write(out, sound.Sound(render(preset, seed), 1, RATE))
        return StageOutput({"audio": out}, kinds={"audio": "audio.wav"}, seed=seed, metadata={"preset": preset})


__all__ = ["PRESETS", "ProceduralSfx", "render"]


PROVIDERS = (ProceduralSfx,)
