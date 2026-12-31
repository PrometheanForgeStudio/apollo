"""Follow one thing through a video (SAM 2.1, `muse.segment`): its mask, and it cut out."""

from __future__ import annotations

import json
from pathlib import Path

from hephaestus import procs
from muse import segment
from hephaestus.components.python_env import ai_python
from hephaestus.licensing import LicenceRecord
from hephaestus.providers.contract import Capability, Provider, ProviderStatus, Requirements, StageContext, StageOutput
from muse.providers.video import _ffmpeg

SCRIPT = Path(__file__).resolve().parents[1] / "ai_scripts" / "video" / "track.py"
MOST_FRAMES = 240


class SamTrack(Provider):
    order = 450
    id = "sam-track"
    name = "Tracking by SAM 2"
    homepage = f"https://huggingface.co/{segment.REPO}"
    kind = "python-worker"
    generative_ai = False
    capabilities = [Capability("video.track", "Follow one thing through a video", inputs={"video": "video.mp4"},
                               outputs={"mask": "video.mp4", "cut": "video.mp4", "report": "report.json"})]
    requirements = Requirements(accelerators=("metal", "cuda", "cpu"), min_memory_gb=16, disk_gb=1,
                                evidence="run on an Apple M1 Pro with 16 GB")
    licences = [LicenceRecord("SAM 2.1 large", "commercial-clear", weights_licence="Apache-2.0",
                              source_url=homepage, verified_on="2026-12-31")]

    def detect(self) -> ProviderStatus:
        left = [] if _ffmpeg() else ["ffmpeg not found on PATH (set APOLLO_FFMPEG)"]
        if not (ai_python() and segment.weights().is_file()):
            left.append("download SAM 2.1 on Models & tools")
        return ProviderStatus(not left, missing=left, message="ready" if not left else "; ".join(left))

    def run(self, ctx: StageContext) -> StageOutput:
        status = self.detect()
        if not status.installed:
            raise RuntimeError("; ".join(status.missing))
        work, p = ctx.work_dir.resolve(), ctx.params
        try:
            point = [float(v) for v in str(p.get("point") or "0.5,0.5").split(",")]
        except ValueError:
            point = []
        if len(point) != 2 or not all(0 <= v <= 1 for v in point):
            raise RuntimeError("the point is two numbers from 0 to 1, across and down: 0.5,0.5")
        frames, masks = work / "frames", work / "masks"
        frames.mkdir()
        masks.mkdir()
        fps = float(p.get("fps") or 12)

        def ffmpeg(*args: str) -> None:
            procs.run([_ffmpeg(), "-v", "error", "-y", *args], ctx.log, cwd=work, timeout_s=1800,
                      cancelled=ctx.cancelled)

        ffmpeg("-protocol_whitelist", "file", "-i", str(ctx.inputs["video"].resolve()), "-vf",
               f"fps={fps},pad=ceil(iw/2)*2:ceil(ih/2)*2", "-frames:v", str(MOST_FRAMES), str(frames / "%05d.png"))
        if not any(frames.iterdir()):
            raise RuntimeError("the video gave no frames")
        report = work / "track.json"
        asked = work / "asked.json"
        asked.write_text(json.dumps({"frames": str(frames), "masks": str(masks), "report": str(report),
                                     "model": str(segment.weights().parent), "point": point,
                                     "frame": int(float(p.get("time") or 0) * fps)}), encoding="utf-8")
        procs.run([ai_python(), str(SCRIPT), str(asked)], ctx.log, cwd=work, timeout_s=ctx.timeout_s or 3600,
                  cancelled=ctx.cancelled)
        picture = ["-framerate", str(fps), "-i", str(frames / "%05d.png")]
        matte = ["-framerate", str(fps), "-i", str(masks / "%05d.png")]
        ffmpeg(*matte, "-c:v", "libx264", "-pix_fmt", "yuv420p", str(work / "mask.mp4"))
        ffmpeg(*picture, *matte, "-filter_complex", "[0][1]alphamerge", "-c:v", "libvpx-vp9",
               "-pix_fmt", "yuva420p", "-b:v", "0", "-crf", "30", str(work / "cut.webm"))
        return StageOutput({"mask": work / "mask.mp4", "cut": work / "cut.webm", "report": report},
                           kinds={"mask": "video.mp4", "cut": "video.mp4", "report": "report.json"},
                           model="SAM 2.1 large")


PROVIDERS = (SamTrack,)
