"""Every `python -m tools` command, read from the CLI itself, and the arguments a form makes.

The server builds the arguments from the schema: it never runs a command line the browser wrote.
"""

import re
import shlex
import time

from prometheus.studio.pipeline import read_schema
from prometheus.studio.projects import Project

# These load a model, Blender or an engine: one at a time, in order.
HEAVY = (("asset", "run"), ("asset", "resume"), ("benchmark", "run"), ("validate",))
# A licence approval, or installing someone else's code, is a person's decision with its own dialog.
# The command runner is also an agent's tool, so it does not run these.
PERSON_ONLY = (
    ["component", "accept"],
    ["addon", "add"],
    ["nodes", "approve"],
    ["comfy", "approve"],
)
# What the chat's run_command tool leaves out: a person's decisions, and commands that another
# tool runs with more checks.
_TOOLS_PAGE = "A person does this on the Models & tools page."
_PIPELINE = "Use run_pipeline or propose_run, which check what a pipeline is given."
NOT_FOR_AGENTS = {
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
_cache: tuple[float, dict] | None = None


class CommandError(ValueError):
    pass


def tree(project: Project, refresh: bool = False) -> dict:
    global _cache
    if refresh or _cache is None or time.monotonic() - _cache[0] > 60:
        _cache = (time.monotonic(), read_schema(project))
    return _cache[1]


def find(root: dict, path: list[str]) -> dict:
    node = root
    for name in path:
        node = next((c for c in node["commands"] if c["name"] == name), None)
        if node is None:
            raise CommandError("No such command")
    if node is root or node["commands"]:
        raise CommandError("No such command")
    return node


def for_agents(root: dict) -> dict[str, dict]:
    """The commands an agent may run, by name."""
    if not root["commands"]:
        name = " ".join(root["path"])
        return {} if name in NOT_FOR_AGENTS else {name: root}
    return {n: c for child in root["commands"] for n, c in for_agents(child).items()}


def lane(path: list[str]) -> str:
    return "heavy" if any(tuple(path[: len(p)]) == p for p in HEAVY) else "light"


def _words(value: str) -> list[str]:
    """Split a typed value into words, keeping "quoted phrases" together."""
    return [a or b or c for a, b, c in re.findall(r'"([^"]*)"|\'([^\']*)\'|(\S+)', value)]


def person_only(stage: str) -> bool:
    """Whether only a person may approve this stage: a change script, a download, or a workflow's
    build script step."""
    return stage in ("change", "download") or bool(re.fullmatch(r"build(-[0-9]+)?", stage))


def build_args(command: dict, values: dict[str, str | bool]) -> list[str]:
    if command["path"] in PERSON_ONLY:
        raise CommandError("A person does this in the web app, on its own page")
    # The same for letting an agent's change script run (ADR 0008).
    approving = command["path"] == ["asset", "approve"] and values.get("approve") is True
    if approving and person_only(str(values.get("stage", "")).strip()):
        raise CommandError("A person approves a change script or a download, on the asset's page")
    positional: list[str] = []
    optional: list[str] = []
    for opt in command["options"]:
        value = values.get(opt["dest"])
        label = opt["flag"] or opt["dest"]
        if opt["kind"] == "flag":
            if (value is True) != (opt["default"] is True) and opt["flag"]:
                optional.append(opt["flag"])
            continue
        text = value.strip() if isinstance(value, str) else ""
        if not text:
            if opt["required"]:
                raise CommandError(f"{label} is required")
            continue
        if opt["default"] is not None and str(opt["default"]) == text and not opt["positional"]:
            continue
        nargs = opt["nargs"]
        many = nargs in ("*", "+") or (isinstance(nargs, int) and nargs > 1)
        words = _words(text) if many or opt["kind"] == "list" else [text]
        if opt["kind"] == "number":
            for word in words:
                try:
                    number = float(word)
                except ValueError:
                    raise CommandError(f'{label} must be a number, not "{word}"') from None
                if opt["integer"] and not number.is_integer():
                    raise CommandError(f"{label} must be a whole number")
        if isinstance(nargs, int) and len(words) != nargs:
            raise CommandError(f"{label} takes {nargs} values")
        if opt["choices"] and any(w not in [str(c) for c in opt["choices"]] for w in words):
            raise CommandError(f"{label} must be one of {', '.join(map(str, opt['choices']))}")
        if opt["positional"]:
            # A value starting with "-" would be read as an option.
            if any(w.startswith("-") for w in words):
                raise CommandError(f"{label} can't start with a dash")
            positional += words
        elif opt["kind"] == "list":
            for word in words:
                optional += [f"{opt['flag']}={word}"]
        elif len(words) == 1:
            optional.append(f"{opt['flag']}={words[0]}")
        else:
            optional += [opt["flag"], *words]
    return [*command["path"], *positional, *optional]


def shell_line(args: list[str]) -> str:
    """How the command reads in a terminal, for showing and copying."""
    return shlex.join(["python", "-m", "tools", *args])
