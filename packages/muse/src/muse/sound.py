"""Edits on 16-bit PCM audio, with the standard library only.

ffmpeg decodes and encodes (see providers/ffmpeg_audio.py); what has to be exact to the sample
(silence trimming, fades, the loop) happens here.
"""

from __future__ import annotations

import math
import sys
import wave
from array import array
from dataclasses import dataclass
from pathlib import Path

SILENCE_DB = -50.0
BEATS_PER_BAR = 4


@dataclass
class Sound:
    samples: array          # interleaved signed 16-bit
    channels: int
    rate: int

    @property
    def frames(self) -> int:
        return len(self.samples) // self.channels

    @property
    def seconds(self) -> float:
        return self.frames / self.rate

    def slice(self, start: int, end: int) -> "Sound":
        return Sound(self.samples[start * self.channels:end * self.channels], self.channels, self.rate)


def read(path: Path) -> Sound:
    with wave.open(str(path), "rb") as f:
        if f.getsampwidth() != 2:
            raise ValueError(f"{path.name}: expected 16-bit PCM")
        samples = array("h", f.readframes(f.getnframes()))
        channels, rate = f.getnchannels(), f.getframerate()
    if sys.byteorder == "big":
        samples.byteswap()
    return Sound(samples, channels, rate)


def write(path: Path, sound: Sound) -> None:
    samples = sound.samples
    if sys.byteorder == "big":
        samples = array("h", samples)
        samples.byteswap()
    with wave.open(str(path), "wb") as f:
        f.setnchannels(sound.channels)
        f.setsampwidth(2)
        f.setframerate(sound.rate)
        f.writeframes(samples.tobytes())


def _clip(value: float) -> int:
    return max(-32768, min(32767, round(value)))


def audible_range(sound: Sound, threshold_db: float = SILENCE_DB) -> tuple[int, int] | None:
    """First and one-past-last frame louder than the threshold, or None for a silent file."""
    level = int(32767 * 10 ** (threshold_db / 20))
    step, total = sound.channels, len(sound.samples)
    first = next((i for i in range(total) if abs(sound.samples[i]) > level), None)
    if first is None:
        return None
    last = next(i for i in range(total - 1, -1, -1) if abs(sound.samples[i]) > level)
    return first // step, last // step + 1


def trim_silence(sound: Sound, pad_s: float = 0.005) -> Sound:
    found = audible_range(sound)
    if found is None:
        raise ValueError("the audio is silent")
    pad = int(pad_s * sound.rate)
    return sound.slice(max(0, found[0] - pad), min(sound.frames, found[1] + pad))


def cut_intro_and_ending(sound: Sound, drop_db: float = 9.0) -> Sound:
    """Without the quiet start and the fade-out a composed piece has, which a loop would repeat.

    Cuts half-second windows at either end that are well under the middle loudness."""
    size = sound.rate // 2
    count = sound.frames // size
    if count < 4:
        return sound
    levels = []
    for n in range(count):
        window = sound.samples[n * size * sound.channels:(n + 1) * size * sound.channels]
        levels.append(math.sqrt(math.fsum(x * x for x in window) / len(window)))
    floor = sorted(levels)[count // 2] * 10 ** (-drop_db / 20)
    loud = [n for n, level in enumerate(levels) if level >= floor]
    if not loud:
        return sound
    end = sound.frames if loud[-1] == count - 1 else (loud[-1] + 1) * size
    return sound.slice(loud[0] * size, end)


def fade(sound: Sound, in_s: float = 0.0, out_s: float = 0.0) -> Sound:
    samples = array("h", sound.samples)
    n_in = min(int(in_s * sound.rate), sound.frames)
    n_out = min(int(out_s * sound.rate), sound.frames)
    for frame in range(n_in):
        gain = frame / n_in
        for c in range(sound.channels):
            i = frame * sound.channels + c
            samples[i] = _clip(samples[i] * gain)
    for n in range(n_out):
        gain = n / n_out
        frame = sound.frames - 1 - n
        for c in range(sound.channels):
            i = frame * sound.channels + c
            samples[i] = _clip(samples[i] * gain)
    return Sound(samples, sound.channels, sound.rate)


def loop_length(available_s: float, wanted_s: float, bpm: float | None) -> tuple[float, int | None]:
    """How long the loop should be: whole bars (4/4) when the tempo is known, so it stays in time."""
    longest = min(available_s, wanted_s)
    if not bpm:
        return longest, None
    bar = BEATS_PER_BAR * 60.0 / bpm
    bars = int(min(available_s, wanted_s + bar / 2) / bar + 1e-6)
    if bars < 1:
        raise ValueError(f"too short to hold one bar at {bpm:g} BPM")
    return bars * bar, bars


def make_loop(sound: Sound, length: int, overlap: int) -> Sound:
    """The first `length` frames, with what came after them faded into the start.

    The last frame of the result is followed, on repeat, by what followed it in the source."""
    if length + overlap > sound.frames or overlap > length:
        raise ValueError("not enough audio after the loop to blend its ends")
    ch = sound.channels
    out = array("h", sound.samples[:length * ch])
    for frame in range(overlap):
        x = frame / overlap
        # Equal power: the two sides are different material, so their energies add.
        rise, fall = math.sin(x * math.pi / 2), math.cos(x * math.pi / 2)
        for c in range(ch):
            i = frame * ch + c
            out[i] = _clip(sound.samples[i] * rise + sound.samples[length * ch + i] * fall)
    return Sound(out, ch, sound.rate)


def seam(sound: Sound) -> dict:
    """The jump from the last frame back to the first, beside the jumps around it."""
    ch, s = sound.channels, sound.samples
    jump = max(abs(s[c] - s[len(s) - ch + c]) for c in range(ch))
    near = min(sound.frames - 1, sound.rate // 2)
    steps = []
    for start in (0, sound.frames - near - 1):
        steps += [abs(s[(f + 1) * ch + c] - s[f * ch + c]) for f in range(start, start + near) for c in range(ch)]
    steps.sort()
    typical = steps[int(len(steps) * 0.999)] if steps else 0
    return {"jump": jump, "typical": typical, "clean": jump <= max(typical * 1.5, 64)}
