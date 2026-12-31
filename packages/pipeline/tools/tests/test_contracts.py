"""What the restructure must not change (ADR 0013): the node types a saved workflow names, with their
ports and settings, and the `apollo` commands with their arguments.

After a change that is meant, run
`UPDATE_SNAPSHOTS=1 python3 -m unittest tools.tests.test_contracts` and commit the files.
"""

import argparse
import json
import os
import unittest
from pathlib import Path

from hephaestus.workflow.registry import NODE_TYPES
from apollo_games.lib.cli import build_parser

SNAPSHOTS = Path(__file__).with_name("snapshots")


def nodes() -> dict:
    """Ports and setting names only: titles and choices may differ by what is installed."""
    return {name: {"inputs": sorted(kind.inputs), "many": sorted(kind.many), "outputs": sorted(kind.outputs),
                   "params": sorted(kind.params), "required": sorted(kind.required)}
            for name, kind in NODE_TYPES.items()}


def commands(parser=None, path: str = "") -> dict:
    """Every command with its flags and positional names."""
    parser = parser or build_parser()
    found, own = {}, []
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            for name, child in action.choices.items():
                found.update(commands(child, f"{path} {name}".strip()))
        elif not isinstance(action, argparse._HelpAction):
            own.extend(action.option_strings or [action.dest])
    if path:
        found[path] = sorted(own)
    return found


class Contracts(unittest.TestCase):
    def check(self, name: str, now: dict):
        path = SNAPSHOTS / name
        if os.environ.get("UPDATE_SNAPSHOTS"):
            path.write_text(json.dumps(now, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        then = json.loads(path.read_text("utf-8"))
        changed = sorted(k for k in {*then, *now} if then.get(k) != now.get(k))
        self.assertEqual([], changed, f"{name} changed")

    def test_node_types(self):
        self.check("node_types.json", nodes())

    def test_commands(self):
        self.check("commands.json", commands())


if __name__ == "__main__":
    unittest.main()
