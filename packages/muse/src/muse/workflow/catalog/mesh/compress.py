"""Compressed copies for the web: the `mesh.compress` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "mesh.compress"


NODE = NodeType(
    "mesh.compress",
    "gltfpack",
    inputs={"mesh": "mesh", "lod1": "lod", "lod2": "lod", "lod3": "lod"},
    optional_inputs=("lod1", "lod2", "lod3"),
    outputs={
        "mesh": ("web-mesh", "mesh"),
        "lod1": ("web-mesh", "lod1"),
        "lod2": ("web-mesh", "lod2"),
        "lod3": ("web-mesh", "lod3"),
    },
    title="Compressed copies for the web",
    timeout_s=900,
    own_id="web",
)
