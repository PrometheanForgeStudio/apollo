"""Write a file under a name of your own: the `export.file` node."""

from __future__ import annotations

import re
import shutil

from tools.core.pipeline import RunState
from tools.core.providers import StageContext, StageOutput
from tools.core.providers.importer import KIND_BY_SUFFIX
from tools.core.workflow.node_type import NodeType


TYPE = "export.file"

# What a picture can be written as besides what it is. Other files keep their own format.
PICTURES = ("png", "jpg", "webp")


def write(state: RunState, ctx: StageContext) -> StageOutput:
    source = ctx.inputs["file"]
    name = str(ctx.params["name"])
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_. -]{0,80}", name):
        raise ValueError("a file name is letters, digits, spaces, dots, dashes and underscores")
    wanted = ctx.params["format"]
    suffix = source.suffix.lower()
    if wanted == "same":
        out = ctx.work_dir / f"{name}{suffix}"
        shutil.copy2(source, out)
    else:
        try:
            from PIL import Image
        except ImportError:
            raise RuntimeError("writing another picture format needs Pillow") from None
        if suffix not in (".png", ".jpg", ".jpeg", ".webp", ".gif", ".tga", ".tiff"):
            raise ValueError(f"only a picture can be written as {wanted}; choose `same` for a {suffix} file")
        out = ctx.work_dir / f"{name}.{wanted}"
        with Image.open(source) as picture:
            picture.convert("RGB" if wanted == "jpg" else "RGBA").save(out)
    kind = KIND_BY_SUFFIX.get(out.suffix, "file")
    return StageOutput({"file": out}, kinds={"file": kind})


NODE = NodeType(
    inputs={"file": "*"},
    outputs={"file": ("*", "file")},
    params={"name": str, "format": str},
    defaults={"name": "export", "format": "same"},
    choices={"format": ("same", *PICTURES)},
    title="Save as a file",
    marks="processed",
    builtin=write,
    gates=("none", "before"),
    preview=True,
)
