"""What a node type is: its ports, its settings and what sets it apart."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable

from tools.core.pipelines import SCRIPT_LIMIT
from tools.core.values import TAKES


APPROVALS = ("none", "before", "after")
ENGINE_EXPORT = "engine.export"
CUSTOM = "custom."
PROSE = ("prompt", "instructions", "instruction", "lyrics", "text", "prompts", "point", "names", "numbers", "captions")


@dataclass(frozen=True)
class NodeType:
    capability: str | None = None  # None: built into Apollo
    provider: str | None = None
    inputs: dict[str, str] = field(default_factory=dict)  # port -> type
    optional_inputs: tuple[str, ...] = ()
    outputs: dict[str, tuple[str, str]] = field(default_factory=dict)  # port -> (type, artifact)
    params: dict[str, type] = field(default_factory=dict)  # name -> str, int, float or bool
    defaults: dict[str, object] = field(default_factory=dict)
    required: tuple[str, ...] = ()
    title: str = ""
    marks: str | None = None
    timeout_s: float | None = None
    optional: bool = False
    builtin: object = None  # the function that does it, when Apollo does
    many: dict[str, tuple[str, str]] = field(default_factory=dict)  # port prefix -> (type, suffix pattern)
    gates: tuple[str, ...] = APPROVALS
    fixed: dict[str, object] = field(default_factory=dict)  # settings a workflow cannot change
    editor: str = ""  # "reroute" or "note": it arranges the graph, and nothing of it runs
    # A custom node's: its pack, and what its class says about its settings.
    pack: str = ""
    # `module.Class` in `diffusion/runtime/`: a built-in node that runs in the worker.
    worker: str = ""
    choices: dict[str, tuple] = field(default_factory=dict)
    limits: dict[str, tuple] = field(default_factory=dict)
    lines: tuple[str, ...] = ()  # text settings that can run to several lines
    # What sets one node apart from the others, said here so that the compiler names no node.
    stage_name: str = ""  # the only id it may have: gates and pages go by it
    own_id: str = ""  # a reserved step name that is this node's to use
    id_pattern: str = ""  # the ids it may have, when there is more than one
    id_problem: str = ""  # what to say when the id does not fit the pattern
    slot: str = ""  # "check" or "export": a workflow has one of each
    engine_step: bool = False  # may be called `engine-…`
    stage_ids: tuple[str, ...] = ()  # the stages it becomes, when not one of its own name
    preview: bool = False  # never the version's main file
    flat_is_generated: bool = False  # in a graph without a mesh, what it gives is the model
    grafts_head: bool = False  # what only feeds it is generated, not processed
    crops_head: bool = False  # what it gives a graft is generated too
    fed_by: str = ""  # a port that does instead of the numbered ones
    optional_many: bool = False  # none of the numbered ones need be connected
    own_file: bool = False  # its file belongs to one run: never asked for
    script_limit: int = SCRIPT_LIMIT
    # Hooks. `configure(nid, values, inputs, params, title) -> (values, title, builtin)` finishes a
    # node's settings; `written(values, title)` undoes it when a pipeline is written as a graph;
    # `check_output(nid, params, port)` says what is wrong with using an output; `expand(approval,
    # inputs, params)` gives the stages of a node that is more than one.
    configure: Callable | None = None
    written: Callable | None = None
    check_output: Callable | None = None
    expand: Callable | None = None
    # `offers() -> {setting: choices}`, for choices that depend on what the person has.
    offers: Callable | None = None
    # `value(settings) -> {port: value}`: it works a value out before the run and is no stage.
    value: Callable | None = None

    @property
    def wirable(self) -> tuple[str, ...]:
        """The settings a wire can give instead: prose only. A script is read by a person before
        it runs, and other settings can name files."""
        if self.pack or self.editor:
            return ()
        return tuple(name for name in self.lines if name in PROSE)

    def takes(self, port: str) -> str | None:
        """The type an input port takes ("a|b": either), or None when there is no such port."""
        if port in self.inputs:
            return self.inputs[port]
        if port in self.wirable:  # text made during the run, or a value worked out before it
            return "text|string"
        # A setting takes a value from a connection, except on a node that is several stages. A
        # script is read by a person before it runs, so no wire writes one.
        if port in self.params and port != "script" and not self.expand:
            return TAKES.get(self.params[port])
        return next(
            (
                kind
                for prefix, (kind, suffix) in self.many.items()
                if port.startswith(prefix) and re.fullmatch(suffix, port[len(prefix) :])
            ),
            None,
        )
