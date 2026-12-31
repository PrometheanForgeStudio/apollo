"""A movement described in words: NVIDIA's Kimodo on MLX (`muse.models.kimodo.install`)."""

from __future__ import annotations

import re
from pathlib import Path

from muse.models.kimodo import install as kimodo_setup
from hephaestus import procs
from hephaestus.licensing import LicenceRecord
from hephaestus.providers.contract import Capability, Provider, ProviderStatus, Requirements, StageContext, StageOutput

# Kimodo's skeleton calls the thigh "Leg" and the calf "Shin"; Apollo's motions use Mixamo's names.
NAMES = {"LeftLeg": "LeftUpLeg", "RightLeg": "RightUpLeg", "LeftShin": "LeftLeg", "RightShin": "RightLeg",
         "Spine1": "Spine", "Spine2": "Spine01", "Chest": "Spine02", "Neck1": "Neck"}


def mixamo_names(bvh: str) -> str:
    """The joints of a BVH's hierarchy under Mixamo's names, all renamed at once."""
    return re.sub(r"(?m)^(\s*(?:ROOT|JOINT)\s+)(\S+)", lambda m: m[1] + NAMES.get(m[2], m[2]), bvh)


class KimodoMotion(Provider):
    order = 380
    id = "kimodo"
    name = "Kimodo text to motion"
    kind = "python-worker"
    homepage = "https://github.com/ch1ppyone/kimodo-mlx"
    generative_ai = True
    capabilities = [Capability("motion.from-text", "Make a person's movement from a description",
                               inputs={}, outputs={"motion": "motion.bvh"})]
    requirements = Requirements(os=("macos",), accelerators=("metal",), min_memory_gb=16, disk_gb=3,
                                evidence="run on an Apple M1 Pro with 16 GB")
    licences = [
        LicenceRecord("Kimodo-SOMA-RP weights", "conditional", weights_licence="NVIDIA Open Model License",
                      source_url="https://huggingface.co/nvidia/Kimodo-SOMA-RP-v1.2", verified_on="2026-12-30",
                      conditions=["The NVIDIA Open Model License's terms apply"]),
        LicenceRecord("Qwen3 text encoder and adapter", "commercial-clear", weights_licence="Apache-2.0",
                      source_url="https://huggingface.co/ubaada/kimodo-qwen3-0.6b-adapter", verified_on="2026-12-30",
                      notes="As their model cards declare"),
    ]

    def detect(self) -> ProviderStatus:
        left = kimodo_setup.missing()
        return ProviderStatus(not left, location=str(kimodo_setup.folder()), missing=left,
                              message="ready" if not left else "download Text to motion on Models & tools")

    def run(self, ctx: StageContext) -> StageOutput:
        if kimodo_setup.missing():
            raise RuntimeError("download Text to motion on Models & tools, or run `apollo component install kimodo`")
        prompt = str(ctx.params["prompt"]).strip()
        seed = int(ctx.params.get("seed") or 1)
        out = ctx.work_dir.resolve()
        kimodo = [str(kimodo_setup.python()), "-I", "-m", "kimodo_mlx"]
        models = ["--models-dir", str(kimodo_setup.models())]
        procs.run([*kimodo, "generate", *models, "--text-encoder", "qwen", f"--prompt={prompt}",
                   "--duration", str(float(ctx.params["seconds"])), "--seed", str(seed), "--stream-encoder",
                   "--output", str(out / "motion.npz")], ctx.log, cwd=out, timeout_s=ctx.timeout_s or 1800,
                  cancelled=ctx.cancelled)
        procs.run([*kimodo, "blender", *models, str(out / "motion.npz"), "--output", str(out / "motion.bvh")],
                  ctx.log, cwd=out, timeout_s=600, cancelled=ctx.cancelled)
        motion = out / "motion.bvh"
        motion.write_text(mixamo_names(motion.read_text(encoding="utf-8")), encoding="utf-8")
        return StageOutput({"motion": motion}, kinds={"motion": "motion.bvh"}, model="Kimodo-SOMA-RP v1.2",
                           seed=seed)


PROVIDERS = (KimodoMotion,)
