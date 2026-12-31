"""
Unified CLI for Apollo's asset pipelines.

Usage:
    python -m tools asset <command> [args]
    python -m tools audio <command> [args]
    python -m tools blender <command> [args]
    python -m tools validate <command> [args]
    python -m tools manifest <command> [args]

The code is in the packages beside this one: `hephaestus` (the engine), `muse` (shared by the
creative apps) and `apollo_games`. This package is the way in, and keeps the old module names.
"""

import sys
from pathlib import Path

# Stage messages use symbols such as "▶". Windows gives a pipe or log file a legacy code page
# that can't encode them, which would end the run with UnicodeEncodeError.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

# Run from the checkout: the packages need no install.
_PACKAGES = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(_PACKAGES / name / "src") for name in ("hephaestus", "muse", "apollo")]

from tools._alias import install  # noqa: E402

install()

from apollo_games.lib.cli import main  # noqa: E402
from hephaestus import profile  # noqa: E402

profile.use("apollo_games.profile", name="apollo")

if __name__ == "__main__":
    main()
