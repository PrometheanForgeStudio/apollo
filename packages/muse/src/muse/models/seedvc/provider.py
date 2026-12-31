"""Re-voice a recording into another voice: Seed-VC v2 on MLX (`muse.models.seedvc.install`).

Seed-VC is GPL-3.0: its own script runs as a separate program, in its own environment.
"""

from __future__ import annotations

from pathlib import Path

from hephaestus import procs
from muse.models.seedvc import install as voice_setup
from hephaestus.licensing import LicenceRecord
from hephaestus.providers.contract import Capability, Provider, ProviderStatus, Requirements, StageContext, StageOutput


class SeedVcVoice(Provider):
    order = 390
    id = "seed-vc"
    name = "Seed-VC voice changer"
    kind = "python-worker"
    homepage = "https://github.com/Plachtaa/seed-vc"
    generative_ai = True
    capabilities = [Capability("audio.change-voice", "Say a recording again in another voice",
                               inputs={"audio": "audio.wav", "voice": "audio.wav"}, outputs={"audio": "audio.wav"})]
    requirements = Requirements(os=("macos",), accelerators=("metal",), min_memory_gb=8, disk_gb=2,
                                evidence="run on an Apple M1 Pro with 16 GB")
    licences = [LicenceRecord("Seed-VC v2 (MLX)", "conditional", code_licence="GPL-3.0", weights_licence="GPL-3.0",
                              source_url="https://huggingface.co/moonbox-dev/Seed-VC-v2-MLX",
                              verified_on="2026-12-30",
                              conditions=["GPL-3.0 applies to the program and weights if you give them to others",
                                          "Use a voice only with that person's consent"])]

    def detect(self) -> ProviderStatus:
        left = voice_setup.missing()
        return ProviderStatus(not left, location=str(voice_setup.folder()), missing=left,
                              message="ready" if not left else "download Voice changer on Models & tools")

    def run(self, ctx: StageContext) -> StageOutput:
        if voice_setup.missing():
            raise RuntimeError("download Voice changer on Models & tools, or run `apollo component install voice-changer`")
        out = ctx.work_dir.resolve() / "voice.wav"
        script = voice_setup.model() / "mlx_model.py"
        procs.run([str(voice_setup.python()), "-I", str(script), str(ctx.inputs["audio"].resolve()),
                   str(ctx.inputs["voice"].resolve()), str(out), "--seed", str(int(ctx.params.get("seed") or 0))],
                  ctx.log, cwd=ctx.work_dir, timeout_s=ctx.timeout_s or 3600, cancelled=ctx.cancelled)
        if not out.exists():
            raise RuntimeError("Seed-VC finished but wrote no sound; see the log")
        return StageOutput({"audio": out}, kinds={"audio": "audio.wav"}, model="Seed-VC v2 fp16")


PROVIDERS = (SeedVcVoice,)
