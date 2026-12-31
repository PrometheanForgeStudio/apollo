"""What a pipeline is: its stages and parameters, and the state of one run."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from tools.core.assets import Library
from tools.core.providers import StageContext, StageOutput


Builtin = Callable[["RunState", StageContext], StageOutput]

# Statuses a stage (and a version waiting on it) can be in while waiting on a
# human approval gate. They are *not* failures: the run pauses with exit 0 and
# `asset resume` continues once the gate is decided.
AWAITING_APPROVAL = "awaiting-approval"
REMOTE_ALLOWED = "remote providers allowed for this run"


@dataclass
class Stage:
    id: str
    capability: str | None = None          # provider stage: the capability it needs
    provider: str | None = None            # default provider id (overridable: params["provider.<id>"])
    builtin: Builtin | None = None         # engine-internal stage (validate, package)
    inputs: dict[str, str] = field(default_factory=dict)   # name -> "<stage>:<artifact>"
    params: dict[str, Any] = field(default_factory=dict)   # resolved params for this stage
    marks: str | None = None               # completion level reached when this stage passes
    idempotent: bool = True
    retries: int = 0
    timeout_s: float | None = None
    optional: bool = False                 # failure / unavailability recorded, run continues
    approval: str | None = None            # None | "before" | "after": human approval gate
    title: str = ""
    # Settings a wire gives: name -> the text around it, `{}` where it goes. The input of the
    # same name is the text's file.
    wired: dict[str, str] = field(default_factory=dict)
    # The input that is a list: the stage runs once for each of its items, and gives lists.
    each: str | None = None
    # Inputs that are lists of which one item is used: name -> its number, from 1.
    take: dict[str, int] = field(default_factory=dict)


@dataclass
class ParamSpec:
    name: str
    label: str
    kind: str = "text"            # text | number | choice | file | bool | textarea
    default: Any = None
    choices: list[str] | None = None
    help: str = ""
    required: bool = False
    show_when: dict[str, list[str]] | None = None   # {"source": ["image"]}


@dataclass
class Pipeline:
    id: str
    title: str
    category: str
    description: str
    params: list[ParamSpec]
    build: Callable[[dict], list[Stage]]
    main_artifact: str                     # "<stage>:<artifact>"
    follow_validate: bool = False          # the main model is whatever `validate` checked
    cached: bool = False                   # reuse a stage an earlier version made the same way

    def describe(self) -> dict:
        from dataclasses import asdict
        return {"id": self.id, "title": self.title, "category": self.category, "description": self.description,
                "params": [asdict(p) for p in self.params], "main_artifact": self.main_artifact}


class PlanError(ValueError):
    pass


class StageFailed(RuntimeError):
    pass


@dataclass
class RunState:
    library: Library
    record: dict
    version_dir: Path

    def artifact_path(self, ref: str) -> Path:
        art = self.record["artifacts"].get(ref)
        if not art:
            raise StageFailed(f"input {ref} was not produced")
        return self.version_dir / art["path"]

    def save(self) -> None:
        self.library.save_version(self.record)


def validate_dag(stages: list[Stage]) -> None:
    seen: set[str] = set()
    for s in stages:
        if s.id in seen:
            raise PlanError(f"stage id {s.id!r} used twice")
        if (s.capability is None) == (s.builtin is None):
            raise PlanError(f"stage {s.id}: needs exactly one of capability or builtin")
        for ref in s.inputs.values():
            src = ref.split(":", 1)[0]
            if src not in seen:
                raise PlanError(f"stage {s.id}: input {ref} does not come from an earlier stage")
        seen.add(s.id)
