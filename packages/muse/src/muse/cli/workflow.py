"""`apollo workflow`: pipelines written as a graph."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from muse.workflow import writing
from hephaestus.cli.output import emit, parse_params
from hephaestus.providers import default_registry
from hephaestus.storage import read_json, write_json

NAME = "workflow"
ORDER = 90  # place in `--help`


def add(subparsers) -> None:
    wf = subparsers.add_parser("workflow", help="Pipelines written as a graph (apollo.workflow/1)")
    wfsub = wf.add_subparsers(dest="workflow_cmd", required=True)
    wfc = wfsub.add_parser("check", help="Check a workflow file and resolve its providers without running it")
    wfc.add_argument("file")
    wfc.add_argument("--allow-remote", action="store_true")
    wfc.add_argument("--json", action="store_true")
    wft = wfsub.add_parser("types", help="Every node type, its ports and settings")
    wft.add_argument("--json", action="store_true")
    wfv = wfsub.add_parser("validate", help="Check a workflow file's graph, whatever is installed here")
    wfv.add_argument("file")
    wfv.add_argument("--json", action="store_true")
    wfl = wfsub.add_parser("templates", help="The library of template workflows")
    wfl.add_argument("--json", action="store_true")
    wft = wfsub.add_parser("template", help="Write one template workflow")
    wft.add_argument("template")
    for name in ("category", "kind", "target", "tier"):
        wft.add_argument(f"--{name}", default="", help="Of the asset it is for, for its triangle budget")
    wfe = wfsub.add_parser("export", help="Write the workflow a built-in pipeline builds with these parameters")
    wfe.add_argument("pipeline")
    wfe.add_argument("--param", action="append", default=[], help="name=value (repeat)")
    wfe.add_argument("--out", help="File to write; default: print it")


def run(args: argparse.Namespace) -> int:
    from muse import pipelines, workflow_library
    from hephaestus import workflow
    from hephaestus.pipeline import PlanError, plan

    if args.workflow_cmd == "types":
        types = workflow.node_types()
        emit({"ok": True, "types": types}, args.json, "\n".join(types))
        return 0
    if args.workflow_cmd == "templates":
        found = workflow_library.listing()
        emit({"ok": True, "templates": found}, args.json, "\n".join(f"{t['id']:<24} {t['title']}" for t in found))
        return 0
    if args.workflow_cmd == "template":
        try:
            data = workflow_library.build(
                args.template, {"category": args.category, "kind": args.kind, "target": args.target, "tier": args.tier}
            )
        except (PlanError, ValueError) as e:
            print(f"✗ {e}", file=sys.stderr)
            return 1
        print(json.dumps(data, indent=2))
        return 0
    if args.workflow_cmd == "validate":
        problem = None
        try:
            workflow.compile_workflow(read_json(Path(args.file)))
        except (PlanError, ValueError, OSError) as e:
            problem = str(e)
        emit({"ok": True, "problem": problem}, args.json, problem or "valid")
        return 0
    try:
        if args.workflow_cmd == "export":
            data = writing.export(pipelines.get(args.pipeline), parse_params(args.param))
            if args.out:
                write_json(Path(args.out), data)
                print(f"Wrote {args.out}")
            else:
                print(json.dumps(data, indent=2))
            return 0
        pipe = workflow.compile_workflow(read_json(Path(args.file)))
        graph = read_json(Path(args.file))
        _, rows = plan(pipe, workflow.placeholders(graph), default_registry(), allow_remote=args.allow_remote)
    except (PlanError, KeyError, ValueError, OSError) as e:
        error = str(e.args[0]) if isinstance(e, KeyError) and e.args else str(e)
        if args.workflow_cmd == "export":
            print(f"✗ {error}", file=sys.stderr)
        else:
            emit({"ok": False, "error": error}, args.json, f"✗ {error}")
        return 1
    inputs = graph.get("inputs") or {}
    emit(
        {"ok": True, "pipeline": pipe.id, "inputs": inputs, "plan": rows},
        args.json,
        "\n".join(
            [
                f"input {k:<8} {'default ' + str(v['default']) if 'default' in v else 'required'}"
                for k, v in inputs.items()
            ]
            + [f"{r['id']:<14} {r.get('provider', '')}  {r.get('skip_reason', '')}" for r in rows]
        ),
    )
    return 0
