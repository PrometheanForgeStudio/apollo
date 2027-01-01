"""Run an agent: the `agent.run` node."""

from __future__ import annotations

from hephaestus import agent_answer
from muse.workflow.catalog.shared import NUMBERED
from hephaestus.workflow.node_type import NodeType


TYPE = "agent.run"


def _configure(nid: str, values: dict, inputs: dict, params: dict, title: str) -> tuple:
    """A shape that cannot be checked is refused now, not after the agent has worked."""
    answer = values.get("answer") or "text"
    settled = not {"answer", "choices", "schema"} & set(inputs)  # a wire gives it during the run
    if settled and (found := agent_answer.problem(answer, values.get("choices") or "", values.get("schema") or "")):
        raise ValueError(found)
    return values, title, None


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
    params={"prompt": str, "instructions": str, "answer": str, "choices": str, "schema": str,
            "agent": str, "model": str, "role": str, "skills": str, "seed": int},
    defaults={"answer": "text"},
    choices={"answer": agent_answer.ANSWERS},
    configure=_configure,
    required=("prompt",),
    title="Run an agent",
    marks="generated",
    timeout_s=3600,
    lines=("prompt", "instructions", "choices", "schema"),
    preview=True,  # what it makes is the version's main file only when nothing else is
)
