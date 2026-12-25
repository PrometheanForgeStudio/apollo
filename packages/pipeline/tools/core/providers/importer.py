"""Bring an existing file into the library. Its rights are whatever the user declares: unknown by default."""

from __future__ import annotations

import shutil
from pathlib import Path

from tools.core.licensing import CLASSIFICATIONS, LicenceRecord
from tools.core.providers import Capability, Provider, ProviderStatus, Requirements, StageContext, StageOutput

KIND_BY_SUFFIX = {".glb": "mesh.glb", ".png": "image.png", ".jpg": "image.jpeg", ".jpeg": "image.jpeg",
                  ".webp": "image.webp", ".wav": "audio.wav", ".ogg": "audio.ogg", ".mp3": "audio.mp3", ".flac": "audio.flac"}


class FileImport(Provider):
    id = "file-import"
    name = "Import a file"
    kind = "local-process"
    homepage = "docs/PIPELINES.md#import"
    capabilities = [Capability("source.import", "Copy a file you already have into the asset",
                               inputs={"path": "file path", "licence": "classification", "licence_note": "text"},
                               outputs={"source": "any"})]
    requirements = Requirements(evidence="stdlib file copy")
    licences: list[LicenceRecord] = []

    def detect(self) -> ProviderStatus:
        return ProviderStatus(True, version="builtin", message="built in")

    def run(self, ctx: StageContext) -> StageOutput:
        src = Path(str(ctx.params.get("path") or "")).expanduser()
        if not src.is_file():
            raise FileNotFoundError(f"no such file: {src}")
        kind = KIND_BY_SUFFIX.get(src.suffix.lower())
        if not kind:
            raise ValueError(f"cannot import {src.suffix} files yet; supported: {', '.join(KIND_BY_SUFFIX)}")
        dest = ctx.work_dir / ("source" + src.suffix.lower())
        shutil.copy2(src, dest)
        classification = ctx.params.get("licence") or "unknown"
        if classification not in CLASSIFICATIONS or classification == "commercial-clear":
            # 'commercial-clear' needs a source and date; an import declares it as conditional at best,
            # with the user's note, so a human statement is never shown as verified evidence.
            note = ctx.params.get("licence_note") or ""
            lic = LicenceRecord(f"imported file {src.name}", "conditional" if classification == "commercial-clear" else "unknown",
                                output_terms=note or None,
                                conditions=["declared by the user, not verified"] if classification == "commercial-clear" else [],
                                notes="declared on import")
        else:
            lic = LicenceRecord(f"imported file {src.name}", classification,
                                output_terms=ctx.params.get("licence_note") or None, notes="declared on import")
        return StageOutput({"source": dest}, kinds={"source": kind},
                           metadata={"original_path": str(src)}, licences=[lic])
