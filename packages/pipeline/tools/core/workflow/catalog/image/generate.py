"""Draw a picture: the `image.generate` node."""

from __future__ import annotations

from tools.core.surface_pipelines import FRAMES
from tools.core.workflow.node_type import NodeType


TYPE = "image.generate"


def configure(nid, values, inputs, params, title):
    """Put the frame's text around the prompt."""
    frame = values.pop("frame", None)
    if frame:
        title = title.replace("{}", values["prompt"][:40])
        values["prompt"] = frame.replace("{}", values["prompt"])
    return values, title, None


def written(values, title):
    """Take a known frame off a built-in pipeline's prompt again."""
    for frame in FRAMES:
        before, after = frame.split("{}")
        prompt = str(values.get("prompt") or "")
        if prompt.startswith(before) and prompt.endswith(after):
            subject = prompt[len(before) : len(prompt) - len(after)]
            values.update(prompt=subject, frame=frame)
            title = title.replace(subject[:40], "{}")
            break
    return values, title


NODE = NodeType(
    "image.generate",
    "mflux-flux2",
    outputs={"image": ("image", "image")},
    params={"prompt": str, "seed": int, "width": int, "height": int, "steps": int, "frame": str, "seed_offset": int},
    required=("prompt",),
    title="Draw a picture",
    marks="generated",
    timeout_s=1800,
    lines=("prompt",),
    configure=configure,
    written=written,
)
