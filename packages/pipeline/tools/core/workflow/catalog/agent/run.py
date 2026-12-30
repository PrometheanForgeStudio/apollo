"""Run an agent: the `agent.run` node."""

from __future__ import annotations

from tools.core.workflow.catalog.shared import NUMBERED
from tools.core.workflow.node_type import NodeType


TYPE = "agent.run"


NODE = NodeType(
    "agent.run",
    "apollo-agent",
    # Any number of things for the agent to work from.
    many={"context_": ("*", NUMBERED)},
    optional_many=True,
    # What it replied, and the first file of each kind it wrote; `text` last, so that it is what
    # a version of this node alone is made of.
    outputs={
        "image": ("image", "image"),
        "mesh": ("mesh", "mesh"),
        "audio": ("audio", "audio"),
        "script": ("script", "script"),
        "json": ("json", "json"),
        "text": ("text", "text"),
    },
    params={"prompt": str, "instructions": str, "agent": str, "model": str, "role": str, "seed": int},
    required=("prompt",),
    title="Run an agent",
    marks="generated",
    timeout_s=3600,
    lines=("prompt", "instructions"),
    preview=True,  # what it makes is the version's main file only when nothing else is
)
