"""Versions that are made: run and resume a pipeline or a workflow, and read its graph."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from muse.workflow import versions
from muse import pipelines
from hephaestus import rerun, stage_cache, workflow
from hephaestus.assets import AssetNotFound, Library
from hephaestus.cli.output import emit, parse_params
from hephaestus.pipeline import PlanError
from hephaestus.pipeline import run as run_pipeline
from hephaestus.procs import CancelFlag
from hephaestus.providers import default_registry
from hephaestus.storage import read_json

COMMANDS = ("run", "resume", "workflow", "forget")


def add(asub) -> None:
    ar = asub.add_parser("run", help="Run a pipeline as a new version of the asset")
    ar.add_argument("id")
    ar.add_argument("--pipeline", help="Default: prop-3d")
    ar.add_argument("--workflow", help="An apollo.workflow/1 file to run instead of a built-in pipeline")
    ar.add_argument("--param", action="append", default=[], help="name=value (repeat)")
    ar.add_argument(
        "--files-under",
        action="append",
        metavar="DIR",
        help="A workflow may only import files inside this folder (repeat)",
    )
    ar.add_argument("--until", metavar="NODE", help="Workflow only: run this node and what feeds it, no more")
    ar.add_argument("--node", help="Workflow only: like --until, and make this node's outputs again")
    ar.add_argument(
        "--no-cache",
        action="store_true",
        help="Workflow only: reuse nothing from earlier versions, and draw a new seed",
    )
    ar.add_argument("--from-version", help="Start from this version's params (a revision); --param overrides")
    ar.add_argument("--from-stage", help="With --from-version: keep the stages before this one, run the rest")
    ar.add_argument(
        "--allow-remote", action="store_true", help="Allow remote providers for this run (may upload data, may cost)"
    )
    ar.add_argument("--asked-by", help="Somebody else asks for this run: it waits for a person before anything happens")
    ars = asub.add_parser("resume", help="Continue a failed or cancelled version from where it stopped")
    ars.add_argument("id")
    ars.add_argument("version")
    ars.add_argument("--allow-remote", action="store_true")
    ars.add_argument(
        "--files-under",
        action="append",
        metavar="DIR",
        help="A workflow may only import files inside this folder (repeat)",
    )
    aw = asub.add_parser("workflow", help="The graph a version was made from, to change and run again")
    aw.add_argument("id")
    aw.add_argument("version")
    aw.add_argument("--json", action="store_true")
    af = asub.add_parser("forget", help="Make a workflow node's outputs again next time, without running now")
    af.add_argument("id")
    af.add_argument("stage")


def run(args: argparse.Namespace, lib: Library) -> int:
    cmd = args.asset_cmd
    if cmd == "workflow":
        try:
            record = lib.get_version(args.id, args.version)
            graph = versions.editable(record, lib.version_dir(args.id, args.version))
        except (AssetNotFound, PlanError, KeyError, ValueError, OSError) as e:
            print(f"✗ {e}", file=sys.stderr)
            return 1
        emit({"ok": True, "workflow": graph}, args.json, json.dumps(graph, indent=2))
        return 0
    if cmd == "forget":
        count = workflow.forget(lib, args.id, args.stage)
        emit({"ok": True, "versions": count}, False, f"{args.stage}: {count} version(s) will not be reused")
        return 0
    registry = default_registry()
    if cmd in ("run", "resume"):
        cancel = CancelFlag().install()
        if cmd == "run":
            asset = lib.get(args.id)
            parent = args.from_version
            # Choices carry over to a revision; a one-off order (a spot fix, a skin) does not.
            before = lib.get_version(args.id, parent) if parent else {}
            carried = before.get("params", {})
            given = parse_params(args.param)
            meant = lib.defaults() | {k: v for k, v in asset.items() if v}
            if args.from_stage and not parent:
                print("✗ --from-stage needs --from-version", file=sys.stderr)
                return 1
            graph = None
            try:
                if args.workflow:
                    if args.pipeline:
                        raise ValueError("give --pipeline or --workflow, not both")
                    graph = read_json(Path(args.workflow))
                elif (args.pipeline or "").startswith(workflow.PREFIX):
                    # A version keeps its workflow, so it can run again without the file.
                    if before.get("pipeline") != args.pipeline:
                        raise ValueError(f"{args.pipeline}: give --workflow, or --from-version of a version it made")
                    graph = before["workflow"]
                if graph is None:
                    if args.until or args.node or args.no_cache:
                        raise ValueError("--until, --node and --no-cache are for workflows")
                    name = args.pipeline or "prop-3d"
                    params = pipelines.run_params(name, carried, given, meant, same_build=bool(args.from_stage))
                    params.setdefault("name", asset["name"])
                    params.setdefault("engine", asset.get("engine", "godot"))
                    pipe = pipelines.get(name)
                else:
                    if args.until and args.node:
                        raise ValueError("give --until or --node, not both")
                    until = args.until or args.node
                    pipe = workflow.compile_workflow(graph, until)
                    # What another pipeline was told (a provider for its stage) is not this graph's.
                    same = carried if before.get("pipeline") == pipe.id else {}
                    params = workflow.run_params(graph, same, given, meant)
                    if args.no_cache:
                        if "seed" not in given:
                            params.pop("seed", None)
                    elif params.get("seed") is None:
                        seed = workflow.last_seed(lib, args.id, pipe.id)
                        if seed is not None:
                            params["seed"] = seed
                    pipe.build(dict(params))  # a missing input is said before a version is made
            except (PlanError, ValueError, OSError) as e:
                print(f"✗ {e}", file=sys.stderr)
                return 1
            # What a change or a finish was made from; its parameters are not carried over.
            parent = parent or params.get("change_version")
            if args.from_stage:
                try:
                    kept = rerun.kept_stages(lib, args.id, args.from_version, args.from_stage, pipe, params, registry)
                except (ValueError, OSError) as e:
                    print(f"✗ {e}", file=sys.stderr)
                    return 1
            if graph and args.files_under:
                done = kept if args.from_stage else []
                try:
                    workflow.refuse_files([s for s in pipe.build(dict(params)) if s.id not in done], args.files_under)
                except PlanError as e:
                    print(f"✗ {e}", file=sys.stderr)
                    return 1
            rec = lib.new_version(args.id, pipe.id, params, parent)
            version = rec["version"]
            if graph:
                rec["workflow"] = graph
                if until:
                    rec["until"] = until
                # A stage asked for again is really run again.
                fresh = workflow.node_stages(graph, args.node) if args.node else []
                if args.from_stage:
                    fresh += [s.id for s in pipe.build(dict(params)) if s.id not in kept]
                if args.no_cache:
                    fresh = [stage_cache.ALL]
                if fresh:
                    rec["fresh"] = fresh
                lib.save_version(rec)
            if args.from_stage:
                rerun.keep(lib, args.id, args.from_version, rec, kept)
            if args.asked_by:
                rec["requested_by"] = args.asked_by[:80]
                lib.save_version(rec)
            job = os.environ.get("STUDIO_JOB_DIR")
            if job and Path(job).is_dir():  # what the Studio resumes if this job is interrupted
                Path(job, "version").write_text(version, "utf-8")
            print(f"{args.id} {version}: {pipe.title}" + (f" (revision of {parent})" if parent else ""), flush=True)
        else:
            version = args.version
            record = lib.get_version(args.id, version)
            pipe = versions.pipeline_of(record)
            if record.get("workflow") and args.files_under:
                left = [
                    s
                    for s in pipe.build(dict(record["params"]))
                    if record["stages"].get(s.id, {}).get("status") not in ("completed", "awaiting-approval")
                ]
                try:
                    workflow.refuse_files(left, args.files_under)
                except PlanError as e:
                    print(f"✗ {e}", file=sys.stderr)
                    return 1
        result = run_pipeline(
            lib,
            args.id,
            version,
            pipe,
            registry,
            cancelled=cancel,
            allow_remote=args.allow_remote,
            log=lambda m: print(m, flush=True),
        )
        if not result.get("workflow"):
            try:
                result["graph"] = versions.graph_of(result, lib.asset_dir(result["asset_id"]))
                lib.save_version(result)
            except (PlanError, KeyError, ValueError, OSError) as e:
                print(f"No workflow kept with {version}: {e}", file=sys.stderr)
        print(f"Manifest: {lib.version_dir(args.id, version) / 'version.json'}")
        return 0 if result["status"] in ("completed", "awaiting-approval") else 1
    return 1
