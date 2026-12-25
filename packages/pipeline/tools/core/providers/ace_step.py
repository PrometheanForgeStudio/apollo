"""ACE-Step 1.5 music generation: text + optional duration/seed -> WAV, local Python worker.

Weights are never downloaded from here: if the ACE-Step environment (binary / venv / weights)
is missing the provider reports `not-installed` with the upstream install instructions.
All inference runs locally; nothing is sent to a remote service.
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path

from tools.core import procs
from tools.core.licensing import LicenceRecord
from tools.core.providers import Capability, Provider, ProviderStatus, Requirements, StageContext, StageOutput


def _ace_step_bin() -> str | None:
    return os.environ.get("APOLLO_ACE_STEP") or shutil.which("ace-step")


class AceStep(Provider):
    id = "ace-step"
    name = "ACE-Step 1.5"
    homepage = "https://github.com/ace-step/ACE-Step"
    kind = "python-worker"
    generative_ai = True
    capabilities = [Capability(
        "audio.generate.music",
        "Music from a text prompt (ACE-Step 1.5, local weights)",
        inputs={"prompt": "text", "duration": "float", "seed": "int"},
        outputs={"audio": "audio.wav"})]
    requirements = Requirements(
        os=("macos", "linux", "windows"), accelerators=("cuda", "cpu"),
        min_memory_gb=16, recommended_memory_gb=32, disk_gb=9, network=True,
        evidence="ACE-Step README: ~1.5 GB weights; music generation runs on CPU/CUDA locally")
    install_hint = ("install ACE-Step 1.5 yourself (https://github.com/ace-step/ACE-Step) and set "
                    "APOLLO_ACE_STEP to its binary; Apollo never downloads its weights")
    licences = [
        LicenceRecord("ACE-Step", "not-applicable", code_licence="MIT",
                      source_url="https://github.com/ace-step/ACE-Step", verified_on="2026-12-19"),
    ]

    def detect(self) -> ProviderStatus:
        missing: list[str] = []
        exe = _ace_step_bin()
        if not exe:
            missing.append("ace-step binary not found on PATH (set APOLLO_ACE_STEP)")
        return ProviderStatus(not missing, missing=missing,
                              message="ACE-Step ready" if not missing else "ACE-Step not installed")

    def install(self, log) -> ProviderStatus:
        """ACE-Step is installed by the user; Apollo never downloads its weights."""
        from pathlib import Path as _P
        _P(log).write_text("ACE-Step is not installed by Apollo. Install it yourself: "
                           + self.install_hint + "\n")
        raise RuntimeError("cannot install ACE-Step from Apollo: " + self.install_hint)

    def run(self, ctx: StageContext) -> StageOutput:
        status = self.detect()
        if not status.installed:
            raise RuntimeError("; ".join(status.missing))
        prompt = ctx.params["prompt"]
        duration = float(ctx.params.get("duration") or 30)
        seed = int(ctx.params.get("seed") or 1)
        out = ctx.work_dir / "music.wav"
        procs.run(["ace-step", "--prompt", prompt, "--duration", str(duration),
                   "--seed", str(seed), "--output", str(out)],
                  ctx.log, cwd=ctx.work_dir, timeout_s=ctx.timeout_s, cancelled=ctx.cancelled)
        if not out.exists() or out.stat().st_size == 0:
            raise RuntimeError("ACE-Step finished but wrote no audio; see the log")
        return StageOutput({"audio": out}, kinds={"audio": "audio.wav"},
                           model="ACE-Step 1.5", seed=seed,
                           metadata={"duration_s": duration})


__all__ = ["AceStep"]
