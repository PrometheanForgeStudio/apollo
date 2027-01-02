"""An action is a skill with a form: typed inputs, what it makes, and one agent step.

It is kept as an ordinary project workflow named `action-<name>`, so the editor, chaining, the chat
and Quick tasks need nothing of their own for it. It is kept outside the skill, which can then be
updated.
"""

from typing import Any, Literal

from pydantic import BaseModel, Field

PREFIX = "action-"

# An input's kind, and the node and port that read such a file.
FILES = {
    "picture": ("file.picture", "image"),
    "audio": ("file.audio", "audio"),
    "video": ("file.video", "video"),
    "mesh": ("file.mesh", "mesh"),
}
# In this order the first one asked for is the result.
MADE = {
    "mesh": "a .glb model",
    "audio": "a .wav, .ogg or .mp3 sound",
    "image": "a .png, .jpg or .webp picture",
    "script": "a .py script",
    "json": "a .json file",
}


class ActionInput(BaseModel):
    name: str = Field(pattern=r"^[a-z][a-z0-9_-]{0,40}$")
    label: str = Field(min_length=1, max_length=120)
    kind: Literal["text", "picture", "audio", "video", "mesh"] = "text"
    default: str | None = Field(default=None, description="For text; leave out to require it.")


Output = Literal["image", "mesh", "audio", "script", "json", "text"]


def graph(
    title: str,
    skill: str,
    instruction: str,
    inputs: list[ActionInput],
    outputs: list[Output],
) -> dict[str, Any]:
    """The workflow of an action."""
    if len({given.name for given in inputs}) < len(inputs):
        raise ValueError("Two inputs have the same name")
    declared: dict[str, dict] = {}
    nodes: list[dict] = []
    edges: list[dict] = []

    def wire(source: str, out: str, target: str, port: str) -> None:
        edges.append({"source": source, "sourcePort": out, "target": target, "targetPort": port})

    texts = [given for given in inputs if given.kind == "text"]
    files = [given for given in inputs if given.kind != "text"]
    for given in inputs:
        declared[given.name] = {"title": given.label}

    # The prompt names each text, and a chain of nodes puts the answers in.
    prompt = "\n".join([title, *(f"{given.label}: <<{given.name}>>" for given in texts)])
    for index, given in enumerate(texts):
        node_id = f"text-{given.name}"
        params: dict = {"find": f"<<{given.name}>>", "replace": {"input": given.name}}
        if index:
            wire(nodes[-1]["id"], "string", node_id, "string")
        else:
            params["string"] = prompt
        if given.default is not None:
            declared[given.name]["default"] = given.default
        nodes.append(
            {
                "id": node_id,
                "type": "basic.string-replace",
                "params": params,
                "position": {"x": index * 320, "y": 0},
            }
        )
    for index, given in enumerate(files):
        node_type, port = FILES[given.kind]
        node_id = f"file-{given.name}"
        nodes.append(
            {
                "id": node_id,
                "type": node_type,
                "params": {"path": {"input": given.name}},
                "position": {"x": index * 320, "y": 260},
            }
        )
        wire(node_id, port, "agent", f"context_{index + 1}")

    asked = [instruction.strip()]
    asked += [f"Write {MADE[kind]}." for kind in dict.fromkeys(outputs) if kind in MADE]
    params = {"skills": skill, "instructions": "\n".join(asked)}
    if texts:
        wire(nodes[len(texts) - 1]["id"], "string", "agent", "prompt")
    else:
        params["prompt"] = prompt
    nodes.append(
        {
            "id": "agent",
            "type": "agent.run",
            "params": params,
            "position": {"x": max(len(texts), len(files), 1) * 320, "y": 100},
        }
    )
    made = {
        "schema": "apollo.workflow/1",
        "label": title,
        "inputs": declared,
        "nodes": nodes,
        "edges": edges,
    }
    # The agent step is a preview node: unsaid, an input file or its reply would be the result.
    if main := next((kind for kind in MADE if kind in outputs and kind != "text"), None):
        made["main"] = f"agent:{main}"
    return made
