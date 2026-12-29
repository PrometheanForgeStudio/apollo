"""What the tools of several areas share: refusals and pictures said to the model."""

from pathlib import Path

from pydantic_ai import BinaryContent, ModelRetry


def refused(exc: Exception) -> ModelRetry:
    return ModelRetry(str(exc))  # said to the model, so that it can correct itself


def picture(path: Path | str) -> BinaryContent:
    path = Path(path)
    kind = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}
    return BinaryContent(path.read_bytes(), media_type=kind.get(path.suffix, "image/png"))
