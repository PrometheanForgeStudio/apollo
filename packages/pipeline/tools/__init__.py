"""
Unified CLI for Apollo's asset pipelines.

Usage:
    python -m tools asset <command> [args]
    python -m tools audio <command> [args]
    python -m tools blender <command> [args]
    python -m tools validate <command> [args]
    python -m tools manifest <command> [args]

The code is in the packages beside this one, `muse` (shared by the creative apps) and
`apollo_games`, and in `hephaestus`, the engine, which is a plugin. This package is the way in, and keeps the old module names.
"""

import sys
from pathlib import Path

# Run from the checkout: the packages need no install.
_PACKAGES = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(_PACKAGES / name / "src") for name in ("muse", "apollo")]

# What plugins bring, the engine among it. `prometheus`, which finds them, is the
# server's; at the end of the path, so that nothing here is replaced.
sys.path += [str(_PACKAGES.parent / "apps/server" / src) for src in ("packages/platform/src", "src")]
from prometheus import plugin_paths  # noqa: E402

plugin_paths.add()
from prometheus import engine_checkout  # noqa: E402, F401 - after the plugins

from tools._alias import install  # noqa: E402

install()

from apollo_games.lib.cli import main  # noqa: E402
from hephaestus import profile  # noqa: E402

profile.use("apollo_games.profile", name="apollo")

if __name__ == "__main__":
    main()
