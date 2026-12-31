"""ACE-Step 1.5 music generation: a description -> WAV, by a worker in ACE-Step's own Python.

Weights are never downloaded from here (see tools/core/acestep_setup.py): if anything is missing
the provider reports `not-installed`. All inference runs locally.
"""

from __future__ import annotations

import json
from pathlib import Path

from muse import acestep_setup
from hephaestus import procs
from hephaestus.licensing import LicenceRecord
from hephaestus.providers import Capability, Provider, ProviderStatus, Requirements, StageContext, StageOutput
from muse.lib.ai_defaults import acestep_dir, default_ai_env

WORKER = Path(__file__).resolve().parents[1] / "ai_scripts" / "acestep" / "generate.py"


class AceStep(Provider):
    order = 250
    id = "ace-step"
    name = "ACE-Step 1.5"
    homepage = acestep_setup.REPO
    kind = "python-worker"
    generative_ai = True
    installable = True
    capabilities = [Capability(
        "audio.generate.music",
        "Music from a text description (ACE-Step 1.5, local weights)",
        inputs={"prompt": "text", "lyrics": "text", "duration": "float", "seed": "int", "bpm": "int", "key": "text"},
        outputs={"audio": "audio.wav"})]
    requirements = Requirements(
        os=("macos", "linux", "windows"), accelerators=("cuda", "metal", "cpu"),
        min_memory_gb=16, recommended_memory_gb=32, disk_gb=acestep_setup.DOWNLOAD_GB,
        evidence="upstream turbo model; see docs/PIPELINES.md for what was measured here")
    install_hint = "install ACE-Step 1.5 in Models & tools > Downloads"
    licences = [
        LicenceRecord("ACE-Step 1.5 (source and weights)", "commercial-clear", code_licence="MIT",
                      weights_licence="MIT", source_url="https://huggingface.co/ACE-Step/Ace-Step1.5",
                      verified_on="2026-12-25",
                      notes="The authors state it was trained on licensed, royalty-free and synthetic data; "
                            "not checked by Apollo"),
    ]

    def detect(self) -> ProviderStatus:
        missing = acestep_setup.missing()
        return ProviderStatus(not missing, missing=missing, location=str(acestep_dir()),
                              message="ACE-Step ready" if not missing else "ACE-Step not installed")

    def install(self, log: Path | None = None) -> ProviderStatus:
        acestep_setup.install()
        return self.detect()

    def run(self, ctx: StageContext) -> StageOutput:
        p = ctx.params
        return self._make(ctx, {"prompt": p["prompt"], "lyrics": p.get("lyrics") or "", "duration": float(p["duration"]),
                   "seed": int(p["seed"]), "bpm": p.get("bpm"), "key": p.get("key") or "",
                                "planning": bool(p.get("planning"))})

    def _make(self, ctx: StageContext, request: dict) -> StageOutput:
        status = self.detect()
        if not status.installed:
            raise RuntimeError("; ".join(status.missing))
        asked = ctx.work_dir / "request.json"
        asked.write_text(json.dumps(request, indent=2), encoding="utf-8")
        out = ctx.work_dir / "music.wav"
        env = default_ai_env({"HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1", "PYTHONUNBUFFERED": "1"})
        for name in ("VIRTUAL_ENV", "ACESTEP_CHECKPOINTS_DIR", "ACESTEP_PROJECT_ROOT"):
            env.pop(name, None)
        procs.run([str(acestep_setup.python()), str(WORKER), str(acestep_dir()), str(asked), str(out)],
                  ctx.log, cwd=ctx.work_dir, env=env, timeout_s=ctx.timeout_s, cancelled=ctx.cancelled)
        if not out.exists() or out.stat().st_size == 0:
            raise RuntimeError("ACE-Step finished but wrote no audio; see the log")
        return StageOutput({"audio": out}, kinds={"audio": "audio.wav"}, model="ACE-Step 1.5 turbo",
                           seed=request["seed"], metadata={"duration_s": request["duration"]} if request["duration"] > 0 else {})


class AceStepRepaint(AceStep):
    """A span of a track made again from a description; the rest stays."""

    order = 400
    id = "ace-step-repaint"
    name = "ACE-Step 1.5 repaint"
    capabilities = [Capability("audio.repaint", "Make part of a piece of music again (ACE-Step 1.5)",
                               inputs={"audio": "audio.wav"}, outputs={"audio": "audio.wav"})]

    def detect(self) -> ProviderStatus:
        missing = acestep_setup.missing(planner=False)
        return ProviderStatus(not missing, missing=missing, location=str(acestep_dir()),
                              message="ACE-Step ready" if not missing else "ACE-Step not installed")

    def run(self, ctx: StageContext) -> StageOutput:
        p = ctx.params
        start, end = float(p["start"]), float(p["end"])
        if end != -1 and end <= start:
            raise ValueError("the end of the part must come after its start (-1: the end of the track)")
        return self._make(ctx, {"prompt": p["prompt"], "lyrics": p.get("lyrics") or "", "duration": -1.0,
                                "seed": int(p["seed"]), "planning": False,
                                "source": str(ctx.inputs["audio"].resolve()), "start": start, "end": end})


__all__ = ["AceStep", "AceStepRepaint"]


PROVIDERS = (AceStep, AceStepRepaint)
