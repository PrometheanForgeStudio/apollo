"""FFmpeg audio processing: trim, loop, level, measure and export game audio.

Stdlib + ffmpeg (installed separately by the operator). Never downloads anything; reports
`not-installed` when ffmpeg is absent. Sample-exact edits are in tools/core/sound.py.
"""

from __future__ import annotations

import json
from pathlib import Path

from hephaestus import locate, procs
from muse import sound
from hephaestus.licensing import LicenceRecord
from hephaestus.providers import Capability, Provider, ProviderStatus, Requirements, StageContext, StageOutput

RATE = 48000
PEAK_CEILING = -1.5      # dBTP aimed for, under the -1 dBTP limit (ASSET_QUALITY.md §4)


def _ffmpeg() -> str | None:
    return locate.find("ffmpeg", env_var="APOLLO_FFMPEG", aliases=("ffmpeg.exe",))


class FfmpegAudio(Provider):
    order = 260
    id = "ffmpeg-audio"
    name = "FFmpeg audio processing"
    homepage = "https://ffmpeg.org/"
    kind = "local-process"
    generative_ai = False
    capabilities = [
        Capability(
            "audio.process",
            "Trim, loop, set loudness, measure and export game audio as WAV and OGG (ffmpeg)",
            inputs={"audio": "audio.wav"},
            outputs={"audio": "audio.wav", "ogg": "audio.ogg", "report": "report.json"}),
        Capability("audio.edit", "Cut, fade and join sounds",
                   inputs={"audio": "audio.wav"}, outputs={"audio": "audio.wav"}),
    ]
    requirements = Requirements(
        os=("macos", "linux", "windows"), accelerators=("cpu",),
        min_memory_gb=2, recommended_memory_gb=4, disk_gb=1, network=False,
        evidence="ffmpeg CLI; ebur128 filter for ITU-R BS.1770 integrated loudness and true peak")
    install_hint = ("Install ffmpeg yourself (brew install ffmpeg on macOS; ffmpeg.org elsewhere); "
                    "Apollo never downloads ffmpeg")
    licences = [
        LicenceRecord("FFmpeg", "not-applicable", code_licence="GPL/LGPL v3+",
                      source_url="https://ffmpeg.org/", verified_on="2026-12-19"),
    ]

    def install(self, log) -> ProviderStatus:
        """FFmpeg is installed by the operator (brew/ffmpeg.org); Apollo never downloads it."""
        Path(log).write_text("FFmpeg is not installed by Apollo. Install it yourself: "
                             + self.install_hint + "\n", encoding="utf-8")
        raise RuntimeError("cannot install FFmpeg from Apollo: " + self.install_hint)

    def detect(self) -> ProviderStatus:
        missing = [] if _ffmpeg() else ["ffmpeg not found on PATH (set APOLLO_FFMPEG)"]
        return ProviderStatus(not missing, missing=missing,
                              message="FFmpeg ready" if not missing else "FFmpeg not installed")

    def run(self, ctx: StageContext) -> StageOutput:
        """Params, all optional: trim, one_shot, loop, loop_seconds, bpm, composed, target_lufs."""
        status = self.detect()
        if not status.installed:
            raise RuntimeError("; ".join(status.missing))
        if ctx.capability == "audio.edit":
            return self._edit(ctx)
        p = ctx.params
        one_shot = bool(p.get("one_shot"))
        decoded = ctx.work_dir / "decoded.wav"
        self._ffmpeg(ctx, ["-i", str(ctx.inputs["audio"]), "-vn", "-ar", str(RATE), "-c:a", "pcm_s16le", str(decoded)])
        audio = sound.read(decoded)
        if sound.audible_range(audio) is None:
            raise RuntimeError("the audio is silent")

        report: dict = {}
        if p.get("trim"):
            audio = sound.trim_silence(audio)
        if p.get("loop"):
            if p.get("composed"):
                audio = sound.cut_intro_and_ending(audio)
            audio, report["loop"] = self._loop(audio, p.get("loop_seconds"), p.get("bpm"))
        elif p.get("trim"):
            audio = sound.fade(audio, 0.002, min(0.02, audio.seconds / 4) if one_shot else 0.5)

        edited = ctx.work_dir / "edited.wav"
        sound.write(edited, audio)
        before = self._measure(ctx, edited)
        target = float(p.get("target_lufs") or -24.0)
        peak, loudness = before.get("true_peak_dbtp"), before.get("integrated_lufs")
        if peak is None:
            raise RuntimeError("could not measure the true peak; see the log")
        headroom = PEAK_CEILING - peak
        # One-shots are too short for integrated loudness: set their peak instead.
        gain = headroom if one_shot or loudness is None or loudness <= -69 else min(target - loudness, headroom)
        out = ctx.work_dir / "audio.wav"
        # A plain gain, not a limiter: it changes nothing else, so a loop stays sample-exact.
        self._ffmpeg(ctx, ["-i", str(edited), "-af", f"volume={gain:.2f}dB", "-c:a", "pcm_s16le", str(out)])
        ogg = ctx.work_dir / "audio.ogg"
        report["ogg_encoder"] = self._ogg(ctx, out, ogg)

        done = sound.read(out)
        if "loop" in report:
            report["loop"]["seam"] = sound.seam(done)
        loud = self._measure(ctx, out)
        report.update(duration_s=round(done.seconds, 3), channels=done.channels, sample_rate=done.rate,
                      gain_db=round(gain, 2), loudness=loud, true_peak_dbtp=loud.get("true_peak_dbtp"),
                      passed=_passes(loud))
        for scratch in (decoded, edited):
            scratch.unlink()
        rep = ctx.work_dir / "report.json"
        rep.write_text(json.dumps(report, indent=2), encoding="utf-8")
        return StageOutput({"audio": out, "ogg": ogg, "report": rep},
                           kinds={"audio": "audio.wav", "ogg": "audio.ogg", "report": "report.json"},
                           metadata=report)

    def _edit(self, ctx: StageContext) -> StageOutput:
        """Cut the first sound, put the others after it, then fade the two ends."""
        p = ctx.params
        names = ["audio", *sorted(n for n in ctx.inputs if n.startswith("audio_"))]
        pieces = []
        for name in names:
            decoded = ctx.work_dir / f"{name}.wav"
            cut = []
            if name == "audio":
                start, end = float(p.get("start_s") or 0), float(p.get("end_s") or 0)
                if end and end <= start:
                    raise RuntimeError("the cut ends before it starts")
                cut = ["-ss", str(start), *(["-to", str(end)] if end else [])]
            self._ffmpeg(ctx, ["-i", str(ctx.inputs[name]), *cut, "-vn", "-ar", str(RATE), "-ac", "2",
                               "-c:a", "pcm_s16le", str(decoded)])
            pieces.append(sound.read(decoded))
            decoded.unlink()
        samples = sum((piece.samples for piece in pieces[1:]), pieces[0].samples)
        joined = sound.Sound(samples, pieces[0].channels, pieces[0].rate)
        if not joined.frames:
            raise RuntimeError("the cut left nothing")
        half = joined.seconds / 2
        joined = sound.fade(joined, min(float(p.get("fade_in_s") or 0), half),
                            min(float(p.get("fade_out_s") or 0), half))
        out = ctx.work_dir / "audio.wav"
        sound.write(out, joined)
        return StageOutput({"audio": out}, kinds={"audio": "audio.wav"},
                           metadata={"duration_s": round(joined.seconds, 3)})

    def _loop(self, audio: sound.Sound, wanted, bpm) -> tuple[sound.Sound, dict]:
        bpm = float(bpm) if bpm else None
        # Keep some audio after the loop to blend into its start.
        spare = min(2.0, audio.seconds / 5)
        available = audio.seconds - spare
        seconds, bars = sound.loop_length(available, float(wanted) if wanted else available, bpm)
        length = round(seconds * audio.rate)
        overlap = min(round(spare * audio.rate), audio.frames - length, length)
        return sound.make_loop(audio, length, overlap), {
            "seconds": round(length / audio.rate, 3), "bars": bars, "bpm": bpm,
            "blend_s": round(overlap / audio.rate, 3)}

    def _ffmpeg(self, ctx: StageContext, args: list[str]) -> str:
        return procs.run([_ffmpeg(), "-hide_banner", "-nostdin", "-y", *args], ctx.log, cwd=ctx.work_dir,
                         timeout_s=ctx.timeout_s or 600, cancelled=ctx.cancelled)

    def _measure(self, ctx: StageContext, path: Path) -> dict:
        return parse_ebur128(self._ffmpeg(ctx, ["-nostats", "-i", str(path), "-af",
                                                "ebur128=peak=true:framelog=quiet", "-f", "null", "-"]))

    def _ogg(self, ctx: StageContext, wav: Path, ogg: Path) -> str:
        """Godot and Unity read OGG Vorbis (not Opus). Not every ffmpeg build has libvorbis."""
        try:
            self._ffmpeg(ctx, ["-i", str(wav), "-c:a", "libvorbis", "-q:a", "6", str(ogg)])
            return "libvorbis"
        except procs.ProcessFailed:
            # ffmpeg's own Vorbis encoder: experimental, and stereo only.
            self._ffmpeg(ctx, ["-i", str(wav), "-ac", "2", "-c:a", "vorbis", "-strict", "-2", "-q:a", "6", str(ogg)])
            return "vorbis (ffmpeg built-in)"


def parse_ebur128(output: str) -> dict:
    """The summary ffmpeg's ebur128 filter prints: integrated loudness and true peak."""
    result: dict = {}
    for line in output.splitlines():
        parts = line.split()
        key = {"I:": "integrated_lufs", "Peak:": "true_peak_dbtp"}.get(parts[0] if parts else "")
        if key and len(parts) > 1:
            try:
                result[key] = float(parts[1])
            except ValueError:
                pass
    return result


def _passes(loudness: dict) -> bool:
    tp = loudness.get("true_peak_dbtp")
    return tp is None or tp <= -1.0


__all__ = ["FfmpegAudio", "parse_ebur128"]


PROVIDERS = (FfmpegAudio,)
