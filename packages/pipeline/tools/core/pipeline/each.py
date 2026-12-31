"""A stage run once for each item of a list: what each run gives is gathered into lists."""

from __future__ import annotations

import dataclasses
from pathlib import Path
from typing import Callable

from tools.core import procs
from tools.core import listfiles
from tools.core.providers import StageContext, StageOutput


def one(ctx: StageContext, port: str, number: int) -> Path:
    """Item `number` of the list on `port`, as a file of its own."""
    items = listfiles.items(ctx.inputs[port])
    if not 1 <= number <= len(items):
        raise ValueError(f"{port}: the list holds {len(items)}, there is no number {number}")
    suffix, data = items[number - 1]
    path = ctx.work_dir / f"{port}-{number}{suffix}"
    path.write_bytes(data)
    return path


def run(ctx: StageContext, port: str, once: Callable[[StageContext], StageOutput]) -> StageOutput:
    """`ctx.inputs[port]` is the list; `once` does the stage for one item of it."""
    items = listfiles.items(ctx.inputs[port])
    if not items:
        raise ValueError(f"{port}: the list is empty")
    gathered: dict[str, list[tuple[str, bytes]]] = {}
    licences, model, seed = [], None, None
    for number, (suffix, data) in enumerate(items, 1):
        if ctx.cancelled():
            raise procs.Cancelled()
        work = ctx.work_dir / f"item-{number:04d}"
        work.mkdir(parents=True, exist_ok=True)
        item = work / f"given{suffix}"
        item.write_bytes(data)
        out = once(dataclasses.replace(ctx, work_dir=work, inputs={**ctx.inputs, port: item}))
        for name, path in out.artifacts.items():
            path = Path(path)
            gathered.setdefault(name, []).append((path.suffix.lower(), path.read_bytes()))
        licences += [lic for lic in out.licences if lic not in licences]
        model, seed = out.model, out.seed
    made = {name: listfiles.write(found, ctx.work_dir / name)["list"] for name, found in gathered.items()}
    return StageOutput(made, kinds={name: "image.list" for name in made}, model=model, seed=seed,
                       licences=licences, metadata={"items": len(items)})
