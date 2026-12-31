"""Depth, normals and body pose, run in the vision environment (`muse.models.vision.install`)."""

from __future__ import annotations

import json
from pathlib import Path

from muse import motion_bvh
from muse.models.vision import install as vision_setup
from hephaestus import procs
from hephaestus.licensing import LicenceRecord
from hephaestus.providers.contract import Capability, Provider, ProviderStatus, Requirements, StageContext, StageOutput

SCRIPT = Path(__file__).resolve().parent / "run.py"


class _Vision(Provider):
    kind = "python-worker"
    generative_ai = False
    homepage = "https://github.com/google-ai-edge/mediapipe"
    requirements = Requirements(accelerators=("cpu",), min_memory_gb=8, disk_gb=1,
                                evidence="run on an Apple M1 Pro with 16 GB")

    def detect(self) -> ProviderStatus:
        left = vision_setup.missing()
        return ProviderStatus(not left, location=str(vision_setup.folder()), missing=left,
                              message="ready" if not left else "download Vision on Models & tools")

    def _run(self, ctx: StageContext, action: str, model: str, **args) -> Path:
        if vision_setup.missing():
            raise RuntimeError("download Vision on Models & tools, or run `apollo component install vision`")
        out = ctx.work_dir.resolve() / "out"
        out.mkdir()
        asked = ctx.work_dir.resolve() / "vision.json"
        asked.write_text(json.dumps({"action": action, "out": str(out),
                                     "model": str(vision_setup.model_file(model)), **args}), encoding="utf-8")
        procs.run([str(vision_setup.python()), "-I", str(SCRIPT), str(asked)], ctx.log, cwd=ctx.work_dir,
                  timeout_s=ctx.timeout_s or 1800, cancelled=ctx.cancelled)
        return out


class Metric3dDepth(_Vision):
    order = 330
    id = "metric3d"
    name = "Metric3D depth and normals"
    homepage = "https://github.com/YvanYin/Metric3D"
    capabilities = [Capability("image.depth", "Estimate how far and which way each part of a picture faces",
                               inputs={"image": "image.png"},
                               outputs={"depth": "image.png", "normal": "image.png"})]
    licences = [LicenceRecord("Metric3D v2 ViT-small (ONNX conversion)", "conditional", code_licence="BSD-2-Clause",
                              source_url="https://huggingface.co/onnx-community/metric3d-vit-small",
                              verified_on="2026-12-30",
                              conditions=["The weights carry no licence of their own: the conversion says CC0-1.0"])]

    def run(self, ctx: StageContext) -> StageOutput:
        out = self._run(ctx, "depth", "metric3d-vit-small.onnx", image=str(ctx.inputs["image"].resolve()))
        return StageOutput({"depth": out / "depth.png", "normal": out / "normal.png"},
                           kinds={"depth": "image.png", "normal": "image.png"}, model="Metric3D v2 ViT-small")


class MediaPipePose(_Vision):
    order = 340
    id = "mediapipe-pose"
    name = "MediaPipe body pose"
    capabilities = [
        Capability("image.pose", "Find a person's pose in a picture", inputs={"image": "image.png"},
                   outputs={"pose": "image.png", "points": "report.json"}),
        Capability("video.motion", "Take a person's movement from a video", inputs={"video": "video.mp4"},
                   outputs={"motion": "motion.bvh"}),
    ]
    licences = [LicenceRecord("MediaPipe pose landmarker", "conditional", code_licence="Apache-2.0",
                              source_url="https://ai.google.dev/edge/mediapipe/solutions/vision/pose_landmarker",
                              verified_on="2026-12-30", conditions=["The model file's own terms were not verified"])]

    def run(self, ctx: StageContext) -> StageOutput:
        if ctx.capability == "image.pose":
            out = self._run(ctx, "pose", "pose_heavy.task", image=str(ctx.inputs["image"].resolve()))
            return StageOutput({"pose": out / "pose.png", "points": out / "pose.json"},
                               kinds={"pose": "image.png", "points": "report.json"}, model="MediaPipe pose heavy")
        out = self._run(ctx, "motion", "pose_heavy.task", video=str(ctx.inputs["video"].resolve()))
        seen = json.loads((out / "frames.json").read_text(encoding="utf-8"))
        motion = out / "motion.bvh"
        frames = [{name: tuple(p) for name, p in frame.items()} for frame in seen["frames"]]
        motion.write_text(motion_bvh.bvh(frames, seen["fps"]), encoding="utf-8")
        return StageOutput({"motion": motion}, kinds={"motion": "motion.bvh"}, model="MediaPipe pose heavy")


PROVIDERS = (Metric3dDepth, MediaPipePose)
