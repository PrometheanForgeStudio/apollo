"""Bring an existing file into the library. Its rights are whatever the user declares: unknown by default.

A model in another format than GLB is converted to one by Blender on the way in.
"""

from __future__ import annotations

import shutil
from pathlib import Path

from tools.core import outputs
from tools.core.licensing import CLASSIFICATIONS, LicenceRecord
from tools.core.providers import Capability, Provider, ProviderStatus, Requirements, StageContext, StageOutput

MODELS = (".glb", ".gltf", ".fbx", ".obj", ".stl", ".blend", ".usdz")
"""The model formats taken in."""
MOTIONS = (".bvh", ".glb", ".fbx")
KIND_BY_SUFFIX = {**dict.fromkeys(MODELS, "mesh.glb"), ".png": "image.png", ".jpg": "image.jpeg", ".jpeg": "image.jpeg",
                  ".webp": "image.webp", ".gif": "image.gif",
                  ".tga": "image.tga", ".tiff": "image.tiff", ".avif": "image.avif", ".wav": "audio.wav", ".ogg": "audio.ogg", ".mp3": "audio.mp3", ".flac": "audio.flac",
                  ".pdf": "document.pdf", ".md": "text.markdown", ".txt": "text.plain",
                  ".bvh": "motion.bvh", ".mp4": "video.mp4", ".mov": "video.mp4", ".webm": "video.mp4", ".exr": "image.png"}


# What a person may say that would read as cleared. Nobody has checked it, so it is never recorded as said.
_UNVERIFIABLE = ("commercial-clear", "not-applicable")


def _declared(name: str, params: dict) -> LicenceRecord:
    """The licence record for an imported file. `made_in_apollo` is set only by pipeline code, for
    files the studio made itself (brush masks); no form field reaches it."""
    classification = params.get("licence") or "unknown"
    conditions: list[str] = []
    if classification not in CLASSIFICATIONS:
        classification = "unknown"
    elif classification in _UNVERIFIABLE and not params.get("made_in_apollo"):
        classification, conditions = "conditional", ["declared by the user, not verified"]
    return LicenceRecord(f"imported file {name}", classification, output_terms=params.get("licence_note") or None,
                         conditions=conditions, notes="declared on import")


def take_model(src: Path, dest: Path, work: Path) -> None:
    """The file as a GLB at `dest`. Read where it is, so that the textures beside it are found."""
    if src.suffix.lower() not in MODELS:
        raise ValueError(f"give a model file: {', '.join(MODELS)}")
    if src.suffix.lower() == ".glb":
        shutil.copy2(src, dest)
    else:
        outputs.to_glb(src.resolve(), dest, work)


class FileImport(Provider):
    order = 10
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
        if ctx.params.get("as") == "motion":  # read for its skeleton: not turned into a model
            if src.suffix.lower() not in MOTIONS:
                raise ValueError(f"give a motion file: {', '.join(MOTIONS)}")
            kind = "motion" + src.suffix.lower()
        if not kind:
            raise ValueError(f"cannot import {src.suffix} files yet; supported: {', '.join(KIND_BY_SUFFIX)}")
        if src.suffix.lower() == ".exr":
            dest = ctx.work_dir / "source.png"
            outputs.to_png(src.resolve(), dest, ctx.work_dir)
        elif kind == "mesh.glb" and ctx.params.get("as") != "motion":
            dest = ctx.work_dir / "source.glb"
            take_model(src, dest, ctx.work_dir)
        else:
            dest = ctx.work_dir / ("source" + src.suffix.lower())
            shutil.copy2(src, dest)
        lic = _declared(src.name, ctx.params)
        files, kinds = {"source": dest}, {"source": kind}
        if ctx.params.get("channel"):   # the loaders of the basic nodes give a mask too
            from tools.core.imageops.basic import mask_of

            if not kind.startswith("image."):
                raise ValueError("a mask is read from a picture")
            files["mask"], kinds["mask"] = mask_of(dest, ctx.params["channel"], ctx.work_dir / "mask"), "image.png"
        return StageOutput(files, kinds=kinds, metadata={"original_path": str(src)}, licences=[lic])


PROVIDERS = (FileImport,)
