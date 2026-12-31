"""`apollo benchmark`: a pipeline run's wall time and memory."""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from hephaestus.cli.output import emit, parse_params

NAME = "benchmark"
ORDER = 140  # place in `--help`


def add(subparsers) -> None:
    bench = subparsers.add_parser("benchmark", help="Benchmark a pipeline run: wall time and peak memory")
    bsub = bench.add_subparsers(dest="benchmark_cmd", required=True)
    br = bsub.add_parser("run", help="Run a pipeline once in a temp library and record wall time + peak RSS")
    br.add_argument("pipeline", default="prop-3d", nargs="?", help="Pipeline id (default: prop-3d)")
    br.add_argument("--param", action="append", default=[], help="name=value (repeat)")
    br.add_argument("--concurrency", type=int, default=1, help="Run N pipelines at once (default: 1)")
    br.add_argument("--json", action="store_true", help="Print result as JSON")
    br.add_argument(
        "--baseline",
        default="benchmark_baseline.json",
        help="Baseline file (default: benchmark_baseline.json next to this module)",
    )


def _machine_summary() -> dict:
    from hephaestus.hardware import probe

    hw = probe()
    return {"os": hw.os, "arch": hw.arch, "cpu": hw.cpu, "memory_gb": hw.memory_gb, "python": hw.python}


def _append_baseline(path_str: str, entry: dict) -> None:
    path = Path(path_str)
    try:
        data = json.loads(path.read_text()) if path.exists() else []
    except Exception:
        data = []
    if not isinstance(data, list):
        data = []
    data.append(entry)
    path.write_text(json.dumps(data, indent=2) + "\n")


def run(args: argparse.Namespace) -> int:

    from hephaestus.assets import Library
    from hephaestus.pipeline import run as run_pipeline
    from muse.pipelines import get
    from hephaestus.providers import default_registry

    registry = default_registry()
    try:
        pipe = get(args.pipeline)
    except KeyError as e:
        emit({"ok": False, "error": str(e)}, args.json, f"✗ no such pipeline: {e}")
        return 1

    concurrency = max(1, args.concurrency)
    params = {
        "source": "procedural",
        "recipe": "crate",
        "seed": 1,
        "target_height_m": "1.0",
        "max_triangles": "5000",
        "name": f"bench-{args.pipeline}",
    }
    params.update(parse_params(args.param))

    def _run_one(_idx: int) -> dict:
        lib = Library(Path(tempfile.mkdtemp(prefix=f"apollo-bench-{args.pipeline}-{_idx}-")))
        asset = lib.create(f"bench-{args.pipeline}", category="prop")
        asset_params = dict(params)
        asset_params["name"] = asset["name"]
        version = lib.new_version(asset["id"], pipe.id, asset_params)["version"]

        start_wall = datetime.now(timezone.utc)
        result = run_pipeline(
            lib, asset["id"], version, pipe, registry, cancelled=lambda: False, allow_remote=False, log=lambda m: None
        )
        end_wall = datetime.now(timezone.utc)
        wall_seconds = (end_wall - start_wall).total_seconds()

        stages_out = []
        for sid, st in (result.get("stages") or {}).items():
            stages_out.append(
                {
                    "id": sid,
                    "status": st.get("status"),
                    "seconds": st.get("seconds"),
                    "provider": st.get("provider"),
                }
            )
        stages_out.sort(key=lambda s: s["id"])
        return {
            "ok": result["status"] == "completed",
            "pipeline": pipe.id,
            "version": version,
            "status": result["status"],
            "level": result.get("level"),
            "validation_passed": bool((result.get("validation") or {}).get("passed")),
            "wall_seconds": round(wall_seconds, 3),
            "stages": stages_out,
            "params": asset_params,
            "run_at": end_wall.isoformat(),
        }

    if concurrency == 1:
        results = [_run_one(0)]
        aggregate_tps = None
        batch_seconds = None
    else:
        t0 = datetime.now(timezone.utc)
        with concurrent.futures.ThreadPoolExecutor(max_workers=concurrency) as ex:
            results = list(ex.map(_run_one, range(concurrency)))
        t1 = datetime.now(timezone.utc)
        total_stages = sum(len(r["stages"]) for r in results)
        batch_seconds = round((t1 - t0).total_seconds(), 3)
        aggregate_tps = round(total_stages / batch_seconds, 3) if batch_seconds > 0 else None

    ok = all(r["ok"] for r in results)
    statuses = {r["status"] for r in results}
    status = "completed" if statuses == {"completed"} else (statuses.pop() if len(statuses) == 1 else "mixed")
    wall_seconds = max(r["wall_seconds"] for r in results)

    out = {
        "ok": ok,
        "pipeline": pipe.id,
        "concurrency": concurrency,
        "runs": results,
        "status": status,
        "level": results[0].get("level"),
        "validation_passed": all(r["validation_passed"] for r in results),
        "wall_seconds": round(wall_seconds, 3),
        "batch_seconds": round((t1 - t0).total_seconds(), 3) if concurrency > 1 else None,
        "aggregate_stages_per_second": aggregate_tps,
        "machine": _machine_summary(),
        "params": params,
        "run_at": results[0]["run_at"],
    }
    stage_text = "; ".join(f"{r['version'][:8]}={r['wall_seconds']}s ({r['status']})" for r in results)
    agg_text = f" | aggregate {aggregate_tps} stages/s" if aggregate_tps else ""
    emit(
        out,
        args.json,
        f"{pipe.id}: {status} x{concurrency} in {wall_seconds:.2f}s max per run "
        f"(batch {out['batch_seconds']:.2f}s){agg_text} | {stage_text}",
    )

    for r in results:
        _append_baseline(args.baseline, r)
    return 0 if ok else 1
