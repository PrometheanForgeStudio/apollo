"""Put the parts in place: the `image.place-parts` node."""

from __future__ import annotations

from tools.core.pipelines.steps.sprite_parts import animation_parts
from tools.core.workflow.node_type import NodeType


TYPE = "image.place-parts"


def configure(nid, values, inputs, params, title):
    values["parts"] = animation_parts({"parts": values["parts"]})
    unwired = [p["name"] for p in values["parts"] if f"part_{p['name']}" not in inputs]
    if unwired:
        raise ValueError(f"node {nid}: nothing is connected for {', '.join(unwired)}")
    return values, title, None


NODE = NodeType(
    "image.place-parts",
    "place-parts",
    inputs={"reference": "image"},
    outputs={"placement": ("placement", "placement")},
    params={"parts": list},
    required=("parts",),
    title="Put the parts in place",
    marks="processed",
    timeout_s=1800,
    many={"part_": ("image", "[a-z0-9_-]+")},
    configure=configure,
)
