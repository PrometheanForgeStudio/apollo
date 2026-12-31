"""`apollo provider`: the tools and models Apollo can use."""

from __future__ import annotations

import argparse
import json
import tempfile
from pathlib import Path

from hephaestus.cli.output import emit
from hephaestus.hardware import probe
from hephaestus.providers import default_registry

NAME = "provider"
ORDER = 20  # place in `--help`


def add(subparsers) -> None:
    prov = subparsers.add_parser("provider", help="Tools and models Apollo can use, and whether they run here")
    psub = prov.add_subparsers(dest="provider_cmd", required=True)
    pl = psub.add_parser("list", help="Every provider, its status and its fit for this machine")
    pl.add_argument("--json", action="store_true")
    pl.add_argument("--capability", help="Only providers offering this capability")
    pc = psub.add_parser("check", help="Details for one provider")
    pc.add_argument("id")
    pc.add_argument("--json", action="store_true")
    pi = psub.add_parser("install", help="Install a provider that is missing (e.g. pipx install)")
    pi.add_argument("id")
    pi.add_argument("--json", action="store_true")


def run(args: argparse.Namespace) -> int:
    reg = default_registry()
    if args.provider_cmd == "list":
        hw = probe()
        data = [p.describe(hw) for p in reg.all()]
        if args.capability:
            data = [d for d in data if any(c["id"] == args.capability for c in d["capabilities"])]
        out = {"hardware": hw.to_dict(), "providers": data}
        emit(
            out,
            args.json,
            "\n".join(f"{d['id']:<28} {d['status']['installed'] and 'installed' or 'missing'}" for d in data),
        )
        return 0
    try:
        p = reg.get(args.id)
    except KeyError as e:
        emit({"ok": False, "error": str(e)}, args.json, f"✗ {e}")
        return 1
    if args.provider_cmd == "install":
        with tempfile.TemporaryDirectory() as td:
            log = Path(td) / "install.log"
            status = p.install(log)
            tail = log.read_text(errors="replace")[-4000:] if log.exists() else ""
        out = {"ok": status.installed, "installed": status.installed, "provider": p.describe()}
        emit(out, args.json, (tail or f"{p.id}: {'installed' if status.installed else 'install failed'}").strip())
        return 0 if status.installed else 1
    emit(p.describe(), args.json, json.dumps(p.describe(), indent=2))
    return 0
