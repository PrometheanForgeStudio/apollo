"""`apollo comfy`: ComfyUI workflows and their approval."""

from __future__ import annotations

import argparse

from hephaestus.cli.output import emit

NAME = "comfy"
ORDER = 110  # place in `--help`


def add(subparsers) -> None:
    cf = subparsers.add_parser("comfy", help="ComfyUI workflows and their approval")
    cfsub = cf.add_subparsers(dest="comfy_cmd", required=True)
    cfl = cfsub.add_parser("list", help="The workflows, what they name and whether they are approved")
    cfl.add_argument("--json", action="store_true")
    cfa = cfsub.add_parser("approve", help="Approve a workflow to run, as its file is now")
    cfa.add_argument("name")
    cfa.add_argument("--hash", required=True, help="The hash `comfy list` shows")
    cfa.add_argument("--json", action="store_true")
    cfr = cfsub.add_parser("revoke", help="Take a workflow's approval back")
    cfr.add_argument("name")
    cfr.add_argument("--json", action="store_true")


def run(args: argparse.Namespace) -> int:
    from hephaestus import comfy

    if args.comfy_cmd == "list":
        rows = [comfy.describe(w) for w in comfy.WORKFLOWS.values()]
        emit(
            {"ok": True, "workflows": rows},
            args.json,
            "\n".join(
                f"{r['name']:<20} {'approved' if r['approved'] else 'not approved'}  {r['hash']}  {r['problem']}"
                for r in rows
            )
            or "No ComfyUI workflows.",
        )
        return 0
    workflow = comfy.WORKFLOWS.get(args.name)
    if workflow is None:
        raise ValueError(f"no ComfyUI workflow {args.name}")
    if args.comfy_cmd == "approve":
        comfy.approve(workflow, args.hash)
    else:
        comfy.revoke(workflow)
    emit(
        {"ok": True, "workflow": comfy.describe(workflow)},
        args.json,
        f"{workflow.name}: {'approved' if args.comfy_cmd == 'approve' else 'not approved'}",
    )
    return 0
