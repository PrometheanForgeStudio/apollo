"""`apollo hardware`: what this machine is."""

from __future__ import annotations

import argparse

from tools.core.cli.output import emit
from tools.core.hardware import probe

NAME = "hardware"


def add(subparsers) -> None:
    hw = subparsers.add_parser("hardware", help="What this machine is: OS, CPU, memory, GPUs, disk")
    hw.add_argument("--json", action="store_true")


def run(args: argparse.Namespace) -> int:
    hw = probe()
    emit(hw, args.json, str(hw))
    return 0
