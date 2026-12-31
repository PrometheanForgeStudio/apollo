"""`apollo hardware`: what this machine is."""

from __future__ import annotations

import argparse

from hephaestus.cli.output import emit
from hephaestus.hardware import probe

NAME = "hardware"
ORDER = 10  # place in `--help`


def add(subparsers) -> None:
    hw = subparsers.add_parser("hardware", help="What this machine is: OS, CPU, memory, GPUs, disk")
    hw.add_argument("--json", action="store_true")


def run(args: argparse.Namespace) -> int:
    hw = probe()
    emit(hw, args.json, str(hw))
    return 0
