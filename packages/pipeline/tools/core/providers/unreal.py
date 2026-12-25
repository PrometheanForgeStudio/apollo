"""Unreal Engine import check: headless editor Python validates an imported mesh.

Designed for roadmap D6. Unreal is never downloaded or launched from here: the provider
reports `not-installed` until the operator sets `APOLLO_UNREAL` (or `UE4Editor`/`UnrealEditor`
is on PATH). Import checks run through Unreal's own editor Python (`--run=apollo_unreal_check`).
"""

from __future__ import annotations

from pathlib import Path

from tools.core import locate, procs
from tools.core.licensing import LicenceRecord
from tools.core.providers import Capability, Provider, ProviderStatus, Requirements, StageContext, StageOutput


def _unreal() -> str | None:
    return locate.find("UnrealEditor", env_var="APOLLO_UNREAL",
                       aliases=("UE4Editor", "UnrealEditor.exe", "UE4Editor.exe"))


class UnrealImport(Provider):
    id = "unreal-import"
    name = "Unreal Engine import check"
    homepage = "https://www.unrealengine.com/"
    kind = "engine"
    generative_ai = False
    capabilities = [Capability(
        "engine.import-check.unreal",
        "Import a mesh into Unreal (headless editor Python) and report import results",
        inputs={"mesh": "mesh.glb"}, outputs={"report": "report.json"})]
    requirements = Requirements(
        os=("macos", "windows", "linux"), accelerators=("cpu",),
        min_memory_gb=16, recommended_memory_gb=32, disk_gb=50, network=False,
        evidence="Unreal Engine editor import check; memory numbers are the editor's own minimums")
    install_hint = ("Install Unreal Engine yourself (Epic Games Launcher; EULA governs use; Apollo never downloads it), "
                    "then set APOLLO_UNREAL to the editor binary")
    licences = [
        LicenceRecord("Unreal Engine", "not-applicable", code_licence="proprietary",
                      source_url="https://www.unrealengine.com/", verified_on="2026-12-19",
                      notes="EULA governs use; Apollo does not distribute Unreal"),
    ]

    def install(self, log) -> ProviderStatus:
        """Unreal Engine is installed by the operator; Apollo never downloads it."""
        from pathlib import Path as _P
        _P(log).write_text("Unreal Engine is not installed by Apollo. Install it yourself: "
                           + self.install_hint + "\n")
        raise RuntimeError("cannot install Unreal Engine from Apollo: " + self.install_hint)

    def detect(self) -> ProviderStatus:
        missing: list[str] = []
        exe = _unreal()
        if not exe:
            missing.append("UnrealEditor not found on PATH (set APOLLO_UNREAL)")
        return ProviderStatus(not missing, missing=missing,
                              message="Unreal ready" if not missing else "Unreal not installed")

    def run(self, ctx: StageContext) -> StageOutput:
        status = self.detect()
        if not status.installed:
            raise RuntimeError("; ".join(status.missing))
        exe = _unreal()
        mesh = ctx.inputs["mesh"]
        out = ctx.work_dir / "unreal_report.json"
        procs.run([exe, "-run=apollo_unreal_check", "-mesh", str(mesh), "-out", str(out)],
                  ctx.log, cwd=ctx.work_dir, timeout_s=ctx.timeout_s, cancelled=ctx.cancelled)
        if not out.exists():
            raise RuntimeError("Unreal import check wrote no report; see the log")
        return StageOutput({"report": out}, kinds={"report": "report.json"})


__all__ = ["UnrealImport"]
