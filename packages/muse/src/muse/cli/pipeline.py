"""`apollo pipeline`: the built-in pipelines."""

from __future__ import annotations

import argparse

from hephaestus.cli.output import emit, parse_params
from hephaestus.providers import default_registry

NAME = "pipeline"
ORDER = 80  # place in `--help`


def add(subparsers) -> None:
    pipe = subparsers.add_parser("pipeline", help="Asset pipelines")
    pisub = pipe.add_subparsers(dest="pipeline_cmd", required=True)
    pil = pisub.add_parser("list", help="Every pipeline and its parameters")
    pil.add_argument("--json", action="store_true")
    pip = pisub.add_parser("plan", help="Resolve a pipeline's stages and providers without running it")
    pip.add_argument("pipeline")
    pip.add_argument("--param", action="append", default=[], help="name=value (repeat)")
    pip.add_argument("--json", action="store_true")


def run(args: argparse.Namespace) -> int:
    from muse import pipelines
    from hephaestus.assets import Library
    from hephaestus.pipeline import PlanError, plan
    from hephaestus.progress import add_usual

    if args.pipeline_cmd == "list":
        data = [p.describe() for p in pipelines.PIPELINES.values()]
        emit(data, args.json, "\n".join(f"{p['id']:<14} {p['title']}: {p['description']}" for p in data))
        return 0
    try:
        _, rows = plan(pipelines.get(args.pipeline), parse_params(args.param), default_registry())
    except PlanError as e:
        emit({"ok": False, "error": str(e)}, args.json, f"✗ {e}")
        return 1
    add_usual(rows, Library().root)
    emit(
        {"ok": True, "plan": rows},
        args.json,
        "\n".join(f"{r['id']:<14} {r.get('provider', '')}  {r.get('skip_reason', '')}" for r in rows),
    )
    return 0
