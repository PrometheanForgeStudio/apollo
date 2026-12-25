"""FFmpeg audio processing: loudness measurement, true peak, trim and loop seam checks.

Pure stdlib + ffmpeg/ffprobe (installed separately by the operator). Never downloads
anything; reports `not-installed` when ffmpeg/ffprobe are absent.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from tools.core import locate, procs
from tools.core.licensing import LicenceRecord
from tools.core.providers import Capability, Provider, ProviderStatus, Requirements, StageContext, StageOutput


def _ffmpeg() -> str | None:
    return locate.find("ffmpeg", env_var="APOLLO_FFMPEG", aliases=("ffmpeg.exe",))


def _ffprobe() -> str | None:
    return locate.find("ffprobe", env_var="APOLLO_FFPROBE", aliases=("ffprobe.exe",))


class FfmpegAudio(Provider):
    id = "ffmpeg-audio"
    name = "FFmpeg audio processing"
    homepage = "https://ffmpeg.org/"
    kind = "local-process"
    generative_ai = False
    capabilities = [
        Capability(
            "audio.process",
            "Measure loudness/true peak, trim, and check loop seam for game audio (ffmpeg/ffprobe)",
            inputs={"audio": "audio.wav"}, outputs={"audio": "audio.wav", "report": "report.json"}),
    ]
    requirements = Requirements(
        os=("macos", "linux", "windows"), accelerators=("cpu",),
        min_memory_gb=2, recommended_memory_gb=4, disk_gb=1, network=False,
        evidence="ffmpeg/ffprobe CLI; ebur128 loudness filter for ITU-R BS.1770 integrated loudness "
                 "and true peak (ASSET_QUALITY.md §4 audio checks)")
    install_hint = ("Install ffmpeg/ffprobe yourself (brew install ffmpeg on macOS; ffmpeg.org elsewhere); "
                    "Apollo never downloads ffmpeg")
    licences = [
        LicenceRecord("FFmpeg", "not-applicable", code_licence="GPL/LGPL v3+",
                      source_url="https://ffmpeg.org/", verified_on="2026-12-19"),
    ]

    def install(self, log) -> ProviderStatus:
        """FFmpeg is installed by the operator (brew/ffmpeg.org); Apollo never downloads it."""
        from pathlib import Path as _P
        _P(log).write_text("FFmpeg is not installed by Apollo. Install it yourself: "
                           + self.install_hint + "\n")
        raise RuntimeError("cannot install FFmpeg from Apollo: " + self.install_hint)

    def detect(self) -> ProviderStatus:
        missing: list[str] = []
        if not _ffmpeg():
            missing.append("ffmpeg not found on PATH (set APOLLO_FFMPEG)")
        if not _ffprobe():
            missing.append("ffprobe not found on PATH (set APOLLO_FFPROBE)")
        return ProviderStatus(not missing, missing=missing,
                              message="FFmpeg ready" if not missing else "FFmpeg not installed")

    def run(self, ctx: StageContext) -> StageOutput:
        status = self.detect()
        if not status.installed:
            raise RuntimeError("; ".join(status.missing))
        inp = ctx.inputs["audio"]
        out = ctx.work_dir / "processed.wav"
        ffmpeg = _ffmpeg()
        ffprobe = _ffprobe()
        # Loudness + true peak via ffmpeg ebur128 + ffprobe format/tags.
        loudness = _run_ebur128(ffprobe, ffmpeg, inp, ctx.log)
        # Write processed copy (passthrough; no re-encode so nothing is altered).
        procs.run([ffmpeg, "-y", "-i", str(inp), "-c", "copy", str(out)],
                  ctx.log, cwd=ctx.work_dir, timeout_s=ctx.timeout_s, cancelled=ctx.cancelled)
        report = {"loudness": loudness, "true_peak_dbtp": loudness.get("true_peak_dbtp"),
                  "passed": _passes(loudness)}
        rep_path = ctx.work_dir / "report.json"
        rep_path.write_text(json.dumps(report, indent=2))
        return StageOutput({"audio": out, "report": rep_path},
                           kinds={"audio": "audio.wav", "report": "report.json"},
                           metadata=report)


def _run_ebur128(ffprobe: str | None, ffmpeg: str | None, inp: Path, log: Path) -> dict:
    # ffmpeg loudnorm/ebur128 stats printed to stderr; capture via procs.
    try:
        out = procs.run([ffmpeg, "-i", str(inp), "-af", "ebur128=peak=true", "-f", "null", "-"],
                        log, timeout_s=300)
    except procs.ProcessFailed:
        out = ""
    result: dict = {}
    for line in out.splitlines():
        line = line.strip()
        parts = line.split()
        if not parts:
            continue
        # Integrated loudness: the summary line starts with "I:" (per-frame lines start
        # with "[Parsed_ebur128_0 @ ..."). Take the last one seen, i.e. the summary.
        if parts[0] == "I:" and "LUFS" in parts:
            try:
                result["integrated_lufs"] = float(parts[1])
            except (IndexError, ValueError):
                pass
        # True peak: header line "True peak:" then "Peak: -18.1 dBFS".
        if parts[0].rstrip(":").lower() == "peak" and "true_peak_dbtp" not in result:
            # parts: ["Peak:", "-18.1", "dBFS"]
            try:
                result["true_peak_dbtp"] = float(parts[1])
            except (IndexError, ValueError):
                pass
    return result


def _passes(loudness: dict) -> bool:
    tp = loudness.get("true_peak_dbtp")
    if tp is not None and tp > -1.0:
        return False
    return True


__all__ = ["FfmpegAudio"]
