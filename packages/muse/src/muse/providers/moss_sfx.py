"""MOSS-SoundEffect v2.0: a description -> a sound effect, by a worker in its own Python.

Weights are never downloaded from here (see tools/core/moss_setup.py). All inference runs locally.
"""

from __future__ import annotations

import json
from pathlib import Path

from muse import moss_setup
from hephaestus import procs
from hephaestus.licensing import LicenceRecord
from hephaestus.providers import Capability, Provider, ProviderStatus, Requirements, StageContext, StageOutput
from muse.lib.ai_defaults import default_ai_env

WORKER = Path(__file__).resolve().parents[1] / "ai_scripts" / "moss" / "generate.py"


class MossSoundEffect(Provider):
    order = 280
    id = "moss-sfx"
    name = "MOSS-SoundEffect v2.0"
    homepage = "https://huggingface.co/OpenMOSS-Team/MOSS-SoundEffect-v2.0"
    kind = "python-worker"
    generative_ai = True
    installable = True
    capabilities = [Capability("audio.generate.sfx", "Realistic sound effects from a description (local weights)",
                               inputs={"prompt": "text", "seconds": "float", "seed": "int", "steps": "int"},
                               outputs={"audio": "audio.wav"})]
    requirements = Requirements(
        os=("macos",), accelerators=("metal",), min_memory_gb=16, recommended_memory_gb=24,
        disk_gb=moss_setup.DOWNLOAD_GB,
        evidence="the MLX port's card: 12.2 GB peak for 30 s on an M5 Max; docs/PIPELINES.md for runs here")
    install_hint = "install MOSS-SoundEffect in Models & tools > Downloads"
    licences = [
        LicenceRecord("MOSS-SoundEffect v2.0 (weights, MLX conversion)", "commercial-clear",
                      weights_licence="Apache-2.0", code_licence="Apache-2.0",
                      source_url="https://huggingface.co/OpenMOSS-Team/MOSS-SoundEffect-v2.0",
                      verified_on="2026-12-25",
                      notes="Licence read from the model cards. The authors do not disclose the training data"),
    ]

    def detect(self) -> ProviderStatus:
        missing = moss_setup.missing()
        return ProviderStatus(not missing, missing=missing, location=str(moss_setup.env_dir()),
                              message="MOSS-SoundEffect ready" if not missing else "MOSS-SoundEffect not installed")

    def install(self, log: Path | None = None) -> ProviderStatus:
        moss_setup.install()
        return self.detect()

    def run(self, ctx: StageContext) -> StageOutput:
        status = self.detect()
        if not status.installed:
            raise RuntimeError("; ".join(status.missing))
        p = ctx.params
        request = {"prompt": p["prompt"], "seconds": float(p["seconds"]), "seed": int(p["seed"]),
                   "steps": int(p.get("steps") or 100)}
        asked = ctx.work_dir / "request.json"
        asked.write_text(json.dumps(request, indent=2), encoding="utf-8")
        out = ctx.work_dir / "sfx.wav"
        env = default_ai_env({"HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1", "PYTHONUNBUFFERED": "1"})
        env.pop("VIRTUAL_ENV", None)
        procs.run([str(moss_setup.python()), str(WORKER), str(moss_setup.weights_dir()), str(asked), str(out)],
                  ctx.log, cwd=ctx.work_dir, env=env, timeout_s=ctx.timeout_s, cancelled=ctx.cancelled)
        if not out.exists() or out.stat().st_size == 0:
            raise RuntimeError("MOSS-SoundEffect finished but wrote no audio; see the log")
        return StageOutput({"audio": out}, kinds={"audio": "audio.wav"}, model="MOSS-SoundEffect v2.0 (int4 DiT)",
                           seed=request["seed"], metadata={"seconds": request["seconds"]})


__all__ = ["MossSoundEffect"]


PROVIDERS = (MossSoundEffect,)
