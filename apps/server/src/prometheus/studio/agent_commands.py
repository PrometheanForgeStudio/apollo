"""Which `python -m tools` commands the assistant may run."""

# What the chat's run_command tool leaves out: a person's decisions, and commands that another
# tool runs with more checks.
_TOOLS_PAGE = "A person does this on the Models & tools page."
_PIPELINE = "Use run_pipeline or propose_run, which check what a pipeline is given."
NOT_FOR_AGENTS = {
    "blender-mcp": "Use the open_blender tool.",
    "component accept": _TOOLS_PAGE,
    "component revoke": _TOOLS_PAGE,
    "component install": _TOOLS_PAGE,
    "component remove": _TOOLS_PAGE,
    "provider install": _TOOLS_PAGE,
    "addon add": _TOOLS_PAGE,
    "nodes approve": "A person approves a node pack on the Workflows page.",
    "nodes revoke": "A person does this on the Workflows page.",
    "comfy approve": "A person approves a ComfyUI workflow on the Workflows page.",
    "comfy revoke": "A person does this on the Workflows page.",
    "addon remove": _TOOLS_PAGE,
    "asset approve": "A person decides this on the asset's page.",
    "asset delete": "A person deletes assets.",
    "asset run": _PIPELINE,
    "asset resume": _PIPELINE,
    "benchmark run": _PIPELINE,
    "blender": "Use run_build_script.",
}


def for_agents(root: dict) -> dict[str, dict]:
    """The commands an agent may run, by name."""
    if not root["commands"]:
        name = " ".join(root["path"])
        return {} if name in NOT_FOR_AGENTS else {name: root}
    return {n: c for child in root["commands"] for n, c in for_agents(child).items()}
