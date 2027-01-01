"""`apollo qa`: load a page in a headless browser and check it."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

from hephaestus import profile
from hephaestus.cli.output import emit

NAME = "qa"
ORDER = 150  # place in `--help`


def add(subparsers) -> None:
    qa = subparsers.add_parser(
        "qa", help="Headless-browser QA: load a page, drive it, capture screenshots + report.json"
    )
    qsub = qa.add_subparsers(dest="qa_cmd", required=True)
    qr = qsub.add_parser("run", help="Run a headless QA check against a served page")
    qr.add_argument("url", help="Page URL to load (e.g. http://127.0.0.1:4851/)")
    qr.add_argument("label", help="Short name for qa/out/<label>/")
    qr.add_argument("--quick", action="store_true", help="Shorter hold times (faster smoke check)")
    qr.add_argument("--json", action="store_true", help="Print the report as JSON")


def run(args: argparse.Namespace) -> int:
    cwd = profile.current().launch_folder or Path.cwd()  # the app's harness is beside its `tools`
    check = cwd / "tools" / "qa" / "check.mjs"
    if not check.exists():
        emit({"ok": False, "error": f"qa harness not found: {check}"}, args.json, f"✗ qa harness not found: {check}")
        return 1
    cmd = ["node", str(check), args.url, args.label]
    if args.quick:
        cmd.append("--quick")
    try:
        result = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=300)
    except subprocess.TimeoutExpired:
        emit({"ok": False, "error": "qa check timed out after 300 s"}, args.json, "✗ qa check timed out after 300 s")
        return 1
    report_path = cwd / "qa" / "out" / args.label / "report.json"
    report = None
    if report_path.exists():
        try:
            report = json.loads(report_path.read_text())
        except Exception:
            pass
    out = {"ok": result.returncode == 0, "stdout": result.stdout, "stderr": result.stderr, "report": report}
    if args.json:
        emit(out, True, "")
    else:
        print(result.stdout, end="")
        if result.stderr:
            print(result.stderr, end="", file=sys.stderr)
    return result.returncode
