"""Faces: restored with GFPGAN, and a mouth moved to speech with MuseTalk."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from muse.models.faces import install as faces_setup
from muse.models.lipsync import install as lipsync_setup
from muse.models.vision import install as vision_setup
from hephaestus import procs
from hephaestus.components.python_env import ai_python
from hephaestus.licensing import LicenceRecord
from hephaestus.providers.contract import Capability, Provider, ProviderStatus, Requirements, StageContext, StageOutput
from muse.models.video.provider import _ffmpeg

SCRIPTS = Path(__file__).resolve().parents[1]
MOST_FRAMES = 750
GFPGAN = LicenceRecord("GFPGAN 1.4", "conditional", weights_licence="Apache-2.0",
                       source_url="https://github.com/TencentARC/GFPGAN", verified_on="2026-12-31",
                       conditions=["Its licence file names third-party parts under their own terms, "
                                   "NVIDIA's StyleGAN2 among them"])


class _Frames(Provider):
    """What both do: frames out of a video, a script in another environment, a video back."""

    def _ffmpeg(self, ctx: StageContext, *args: str) -> None:
        procs.run([_ffmpeg(), "-v", "error", "-y", *args], ctx.log, cwd=ctx.work_dir.resolve(), timeout_s=1800,
                  cancelled=ctx.cancelled)

    def _frames(self, ctx: StageContext, fps: float) -> Path:
        frames = ctx.work_dir.resolve() / "frames"
        frames.mkdir()
        if video := ctx.inputs.get("video"):
            self._ffmpeg(ctx, "-protocol_whitelist", "file", "-i", str(video.resolve()), "-vf",
                         f"fps={fps},pad=ceil(iw/2)*2:ceil(ih/2)*2", "-frames:v", str(MOST_FRAMES),
                         str(frames / "%05d.png"))
        else:
            self._ffmpeg(ctx, "-protocol_whitelist", "file", "-i", str(ctx.inputs["image"].resolve()), "-vf",
                         "pad=ceil(iw/2)*2:ceil(ih/2)*2", "-frames:v", "1", str(frames / "00001.png"))
        if not any(frames.iterdir()):
            raise RuntimeError("the video gave no frames")
        return frames

    def _script(self, ctx: StageContext, python, name: str, asked: dict) -> None:
        file = ctx.work_dir.resolve() / f"{name}-{asked.get('action', 'run')}.json"
        file.write_text(json.dumps(asked), encoding="utf-8")
        procs.run([str(python), "-I", str(SCRIPTS / name / "run.py"), str(file)], ctx.log,
                  cwd=ctx.work_dir.resolve(), timeout_s=ctx.timeout_s or 7200, cancelled=ctx.cancelled)


class FaceRestore(_Frames):
    order = 460
    id = "gfpgan"
    name = "Face restoration (GFPGAN)"
    homepage = "https://github.com/TencentARC/GFPGAN"
    kind = "python-worker"
    generative_ai = True
    capabilities = [Capability("image.refine-face", "Sharpen the face in a picture",
                               inputs={"image": "image.png"}, outputs={"image": "image.png"}),
                    Capability("video.refine-faces", "Sharpen the face in a video",
                               inputs={"video": "video.mp4"}, outputs={"video": "video.mp4"})]
    requirements = Requirements(accelerators=("cpu",), min_memory_gb=8, disk_gb=1,
                                evidence="run on an Apple M1 Pro with 16 GB")
    licences = [GFPGAN]

    def detect(self) -> ProviderStatus:
        left = [] if _ffmpeg() else ["ffmpeg not found on PATH (set APOLLO_FFMPEG)"]
        if faces_setup.missing():
            left.append("download Faces on Models & tools")
        return ProviderStatus(not left, missing=left, message="ready" if not left else "; ".join(left))

    def run(self, ctx: StageContext) -> StageOutput:
        if faces_setup.missing():
            raise RuntimeError("download Faces on Models & tools, or run `apollo component install faces`")
        work = ctx.work_dir.resolve()
        fps = float(ctx.params.get("fps") or 24)
        frames = self._frames(ctx, fps)
        made = work / "restored"
        made.mkdir()
        amount = ctx.params.get("amount")
        self._script(ctx, vision_setup.python(), "faces", {
            "action": "restore", "frames": str(frames), "out": str(made),
            "amount": 0.8 if amount is None else float(amount),
            "model": str(faces_setup.folder() / "gfpgan_1.4.onnx"),
            "landmarker": str(faces_setup.folder() / "face_landmarker.task")})
        if ctx.capability == "image.refine-face":
            out = work / "refined.png"
            shutil.copy(made / "00001.png", out)
            return StageOutput({"image": out}, kinds={"image": "image.png"}, model="GFPGAN 1.4")
        out = work / "video.mp4"
        self._ffmpeg(ctx, "-framerate", str(fps), "-i", str(made / "%05d.png"), "-protocol_whitelist", "file",
                     "-i", str(ctx.inputs["video"].resolve()), "-map", "0:v", "-map", "1:a?", "-c:v", "libx264",
                     "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(out))
        return StageOutput({"video": out}, kinds={"video": "video.mp4"}, model="GFPGAN 1.4")


class MuseTalk(_Frames):
    order = 470
    id = "musetalk"
    name = "Lipsync (MuseTalk)"
    homepage = "https://github.com/TMElyralab/MuseTalk"
    kind = "python-worker"
    generative_ai = True
    capabilities = [Capability("video.lipsync", "Move a mouth to speech, in a video or a picture",
                               inputs={"audio": "audio.wav"}, outputs={"video": "video.mp4"})]
    requirements = Requirements(accelerators=("metal", "cuda"), min_memory_gb=16, disk_gb=4,
                                evidence="run on an Apple M1 Pro with 16 GB")
    licences = [LicenceRecord("MuseTalk 1.5", "commercial-clear", weights_licence="MIT", source_url=homepage,
                              verified_on="2026-12-31"),
                LicenceRecord("Whisper tiny", "commercial-clear", weights_licence="Apache-2.0",
                              source_url="https://huggingface.co/openai/whisper-tiny", verified_on="2026-12-31")]

    def detect(self) -> ProviderStatus:
        left = [] if _ffmpeg() else ["ffmpeg not found on PATH (set APOLLO_FFMPEG)"]
        if lipsync_setup.missing():
            left.append("download Lipsync on Models & tools")
        return ProviderStatus(not left, missing=left, message="ready" if not left else "; ".join(left))

    def run(self, ctx: StageContext) -> StageOutput:
        if lipsync_setup.missing():
            raise RuntimeError("download Lipsync on Models & tools, or run `apollo component install lipsync`")
        if not (ctx.inputs.get("video") or ctx.inputs.get("image")):
            raise RuntimeError("connect a video or a picture of a face")
        work, fps = ctx.work_dir.resolve(), 25
        frames = self._frames(ctx, fps)
        speech = work / "speech.wav"
        self._ffmpeg(ctx, "-protocol_whitelist", "file", "-i", str(ctx.inputs["audio"].resolve()), "-ac", "1",
                     "-ar", "16000", "-c:a", "pcm_s16le", str(speech))
        faces = work / "faces.json"
        self._script(ctx, vision_setup.python(), "faces", {
            "action": "find", "frames": str(frames), "out": str(faces),
            "landmarker": str(faces_setup.folder() / "face_landmarker.task")})
        made = work / "spoken"
        made.mkdir()
        self._script(ctx, ai_python(), "lipsync", {
            "models": str(lipsync_setup.folder()), "frames": str(frames), "faces": str(faces),
            "audio": str(speech), "fps": fps, "out": str(made)})
        out = work / "video.mp4"
        self._ffmpeg(ctx, "-framerate", str(fps), "-i", str(made / "%05d.png"), "-i", str(speech), "-c:v",
                     "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(out))
        return StageOutput({"video": out}, kinds={"video": "video.mp4"}, model="MuseTalk 1.5")


PROVIDERS = (FaceRestore, MuseTalk)
